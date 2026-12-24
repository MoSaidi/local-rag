"""Check NVIDIA CUDA access using the existing, offline platform runtime image."""

import ctypes as ct
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

IMAGE = "local-rag-runtime:1"
# TEI GPU builds are compiled per architecture. 1.8.3 needs CUDA 12.2 or newer;
# later releases need 12.9. Other compute capabilities keep embeddings on CPU.
TEI = "ghcr.io/huggingface/text-embeddings-inference:"
TEI_CUDA = {
    "7.5": TEI
    + "turing-1.8.3@sha256:bd102b08fbdb23fa2a0c747c8b2d154c521e3fce20441266c005ad7a101143a0",
    "8.0": TEI + "1.8.3@sha256:274104f179b88e2fdfc20e4d1e5273098f1cbcc2385fdef1687558413af85639",
    "8.6": TEI + "86-1.8.3@sha256:65f792e790f976713a5d2ab2586d93d074203d1f0ec2045e87e60113fbd0e256",
    "8.9": TEI + "89-1.8.3@sha256:1a3d7c897bdaf42cd4d1cad57b3134b91b3b5db129995d30db9fb2fc8bf8fd64",
    "9.0": TEI
    + "hopper-1.8.3@sha256:bf7ce1cbc2704a3d6d7281d78018b417914efc2d2b712e76d8adf70da881befd",
}
MARKER = Path(".local/gpu")


def cuda_devices():
    """Test every visible CUDA device. Also used by the inference supervisor."""
    cuda = ct.CDLL("libcuda.so.1")

    def call(name, *args):
        code = getattr(cuda, name)(*args)
        if code:
            label = ct.c_char_p()
            cuda.cuGetErrorName(code, ct.byref(label))
            raise RuntimeError(f"{name} failed ({label.value.decode() if label.value else code})")

    call("cuInit", 0)
    count = ct.c_int()
    call("cuDeviceGetCount", ct.byref(count))
    devices = []
    for ordinal in range(count.value):
        device = ct.c_int()
        context = ct.c_void_p()
        name = ct.create_string_buffer(256)
        free, total = ct.c_size_t(), ct.c_size_t()
        major, minor = ct.c_int(), ct.c_int()
        ptr = ct.c_uint64()
        try:
            call("cuDeviceGet", ct.byref(device), ordinal)
            call("cuDeviceGetName", name, len(name), device)
            # 75 and 76 are CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR and _MINOR.
            call("cuDeviceGetAttribute", ct.byref(major), 75, device)
            call("cuDeviceGetAttribute", ct.byref(minor), 76, device)
            call("cuDevicePrimaryCtxRetain", ct.byref(context), device)
            call("cuCtxSetCurrent", context)
            call("cuMemGetInfo_v2", ct.byref(free), ct.byref(total))
            size = ct.c_size_t(1024 * 1024)
            call("cuMemAlloc_v2", ct.byref(ptr), size)
            call("cuMemsetD8_v2", ptr, 1, size)
            call("cuCtxSynchronize")
            call("cuMemFree_v2", ptr)
            devices.append(
                dict(
                    ordinal=ordinal,
                    name=name.value.decode(),
                    compute=f"{major.value}.{minor.value}",
                    free=free.value,
                    total=total.value,
                )
            )
        except RuntimeError as exc:
            devices.append(dict(ordinal=ordinal, error=str(exc)))
        finally:
            if context.value:
                cuda.cuCtxSetCurrent(None)
                cuda.cuDevicePrimaryCtxRelease(device)
    return devices


def cuda_probe():
    """Runs in the disposable container. The driver is provided by Docker."""
    devices = cuda_devices()
    if not devices:
        print("No CUDA devices visible in the container.")
    for d in devices:
        if "error" in d:
            print(f"GPU {d['ordinal']} · {d['error']}")
        else:
            print(
                f"GPU {d['ordinal']} · {d['name']} · compute {d['compute']} · "
                f"{d['free'] >> 20} / {d['total'] >> 20} MiB free · CUDA memory test passed"
            )
    return any("error" not in d for d in devices)


def command(args, *, source=None, timeout=10):
    try:
        result = subprocess.run(args, input=source, text=True, capture_output=True, timeout=timeout)
        output = result.stdout.strip()
        if result.returncode:
            output = result.stderr.strip() or output or f"exit {result.returncode}"
        return result.returncode == 0, output
    except subprocess.TimeoutExpired:
        return False, "Timed out"
    except OSError as exc:
        return False, str(exc)


def host_status():
    print("Host graphics devices")
    if shutil.which("lspci"):
        ok, devices = command(["lspci", "-nn"])
        for line in devices.splitlines():
            if ok and any(
                k in line.lower() for k in ("vga compatible", "3d controller", "display controller")
            ):
                print(" ", line)
    else:
        print("  PCI inventory unavailable (lspci missing).")
    smi = shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi"
    if not Path(smi).is_file():
        print("Host driver · nvidia-smi unavailable")
    else:
        ok, info = command(
            [smi, "--query-gpu=name,driver_version,memory.free,memory.total", "--format=csv"]
        )
        print("Host driver ·", "responding" if ok else "unavailable")
        print(info)


def docker_status():
    if not shutil.which("docker"):
        return False, "Docker CLI missing. Install Docker and start its engine."
    ok, details = command(["docker", "info", "--format", "{{.ServerVersion}}"])
    if not ok:
        return False, "Docker engine unavailable. " + details
    ok, _ = command(["docker", "image", "inspect", IMAGE, "--format", "{{.Id}}"])
    if not ok:
        return False, f"Missing {IMAGE}. Run task build first."
    name = "rag-gpu-check-" + uuid.uuid4().hex
    args = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        f"{os.getuid()}:1000",
        "--gpus",
        "all",
        "-i",
        IMAGE,
        "python-runtime",
        "-",
        "--probe",
    ]
    ok, details = command(args, source=Path(__file__).read_text(), timeout=45)
    if details == "Timed out":
        command(["docker", "rm", "-f", name])
    if not ok:
        details += "\nCheck the NVIDIA driver and Docker GPU access. On Linux check NVIDIA Container Toolkit. On WSL2 check the Windows driver and Docker Desktop integration."
    return ok, details


def enable(details):
    """Write the GPU marker read by scripts/compose, choosing a TEI build for the first ready GPU."""
    computes = re.findall(r"· compute (\d+\.\d+) ·.*CUDA memory test passed", details)
    image = TEI_CUDA.get(computes[0]) if computes else None
    MARKER.parent.mkdir(exist_ok=True)
    MARKER.write_text(f"TEI_CUDA_IMAGE={image}\n" if image else "")
    if image:
        print("Embeddings · GPU (TEI", image.split(":")[1].split("@")[0] + ")")
    else:
        print("Embeddings · CPU. No TEI GPU build for compute", computes[0] if computes else "?")


def main(argv=()):
    host_status()
    ready, details = docker_status()
    print("Docker CUDA probe")
    print(details)
    print("CUDA readiness ·", "READY" if ready else "NOT READY")
    if ready and "--enable" in argv:
        enable(details)
    elif ready and not MARKER.exists():
        print("Run task gpu:enable to use the GPU for embeddings and offer it for chat.")
    return 0 if ready else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--probe"]:
        try:
            sys.exit(0 if cuda_probe() else 1)
        except (OSError, AttributeError, RuntimeError) as error:
            print(error)
            sys.exit(1)
    sys.exit(main(sys.argv[1:]))
