from unittest.mock import Mock

import pytest

from scripts import gpu_check


@pytest.mark.parametrize(
    "devices,failed,expected", [(0, [], False), (1, [0], False), (2, [0], True), (1, [], True)]
)
def test_cuda_memory_required(monkeypatch, devices, failed, expected):
    driver = Mock()

    def count(out):
        out._obj.value = devices
        return 0

    driver.cuDeviceGetCount.side_effect = count
    driver.cuMemAlloc_v2.side_effect = [int(i in failed) for i in range(devices)]
    for fn in (
        "cuInit",
        "cuDeviceGet",
        "cuDeviceGetName",
        "cuDeviceGetAttribute",
        "cuDevicePrimaryCtxRetain",
        "cuCtxSetCurrent",
        "cuMemGetInfo_v2",
        "cuMemsetD8_v2",
        "cuCtxSynchronize",
        "cuMemFree_v2",
    ):
        getattr(driver, fn).return_value = 0
    monkeypatch.setattr(gpu_check.ct, "CDLL", lambda _: driver)
    assert gpu_check.cuda_probe() is expected
    assert driver.cuCtxSynchronize.call_count == devices - len(failed)


@pytest.mark.parametrize("ready", [False, True])
def test_docker_result_controls_exit(monkeypatch, ready, capsys):
    monkeypatch.setattr(gpu_check, "host_status", lambda: None)
    monkeypatch.setattr(gpu_check.shutil, "which", lambda name: name)
    run = Mock(side_effect=[(True, "engine"), (True, "image"), (ready, "probe result")])
    monkeypatch.setattr(gpu_check, "command", run)
    assert gpu_check.main() == (0 if ready else 1)
    output = capsys.readouterr().out
    assert ("· READY" if ready else "· NOT READY") in output
    args = run.call_args.args[0]
    assert "--gpus" in args and "--rm" in args and "--pull=never" in args


def test_missing_runtime(monkeypatch):
    monkeypatch.setattr(gpu_check.shutil, "which", lambda name: name)
    monkeypatch.setattr(
        gpu_check, "command", Mock(side_effect=[(True, "engine"), (False, "missing")])
    )
    ok, message = gpu_check.docker_status()
    assert not ok and "task build" in message


@pytest.mark.parametrize(
    "compute,tag", [("8.6", "86-1.8.3@"), ("8.9", "89-1.8.3@"), ("6.1", None), (None, None)]
)
def test_enable_picks_tei_build(monkeypatch, tmp_path, compute, tag):
    marker = tmp_path / ".local" / "gpu"
    monkeypatch.setattr(gpu_check, "MARKER", marker)
    line = f"GPU 0 · Card · compute {compute} · 10 / 20 MiB free · CUDA memory test passed"
    gpu_check.enable(line if compute else "")
    text = marker.read_text()
    assert (tag in text) if tag else text == ""
