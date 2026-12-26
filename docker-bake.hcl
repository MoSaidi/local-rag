# Local builds merge the Compose files selected by scripts/compose.
group "local" {
  targets = ["runtime", "rag-api", "ingest-worker", "llm", "embeddings"]
}

# The GitHub Actions backend needs a runner token and a container builder.
variable "GHA_CACHE" {
  default = false
}

group "ci" {
  targets = ["ci-api", "ci-ingest"]
}

target "runtime" {
  context = "."
  dockerfile = "apps/runtime.Dockerfile"
  tags = ["local-rag-runtime:1"]
}

# BuildKit resolves each Dockerfile's FROM directly from the shared build.
target "_service" {
  contexts = {
    "local-rag-runtime:1" = "target:runtime"
  }
}

target "rag-api" {
  inherits = ["_service"]
  context = "."
  dockerfile = "apps/rag-api/Dockerfile"
}

target "ingest-worker" {
  inherits = ["_service"]
  context = "."
  dockerfile = "apps/ingest/Dockerfile"
}

target "llm" {
  inherits = ["_service"]
  context = "."
}

target "embeddings" {
  inherits = ["_service"]
  context = "."
}

target "ci-api" {
  inherits = ["rag-api"]
  tags = ["local-rag-rag-api:ci"]
  cache-from = GHA_CACHE ? ["type=gha,scope=rag-api"] : []
  cache-to = GHA_CACHE ? ["type=gha,scope=rag-api,mode=max"] : []
}

target "ci-ingest" {
  inherits = ["ingest-worker"]
  tags = ["local-rag-ingest:ci"]
  cache-from = GHA_CACHE ? ["type=gha,scope=ingest"] : []
  cache-to = GHA_CACHE ? ["type=gha,scope=ingest,mode=max"] : []
}
