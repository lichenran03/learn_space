#!/usr/bin/env bash
set -euo pipefail

SETUP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LEARN_DIR="$(dirname "$SETUP_DIR")"

FORK_BASE="git@github.com:lichenran03"

# name|upstream(官方仓库) URL|分支   upstream 为空 = 纯个人仓库
REPOS=(
  "arrow|https://github.com/apache/arrow.git|main"
  "brpc|https://github.com/apache/brpc.git|learn"
  "codon|https://github.com/exaloop/codon.git|develop"
  "flatbuffers|https://github.com/google/flatbuffers.git|master"
  "folly|https://github.com/facebook/folly.git|learn"
  "grpc|https://github.com/grpc/grpc.git|learn"
  "jemalloc|https://github.com/jemalloc/jemalloc.git|dev"
  "matxscript|https://github.com/bytedance/matxscript.git|main"
  "muduo|https://github.com/chenshuo/muduo.git|learn"
  "pytorch|https://github.com/pytorch/pytorch.git|main"
  "taskflow|https://github.com/taskflow/taskflow.git|learn"
  "tensorflow|https://github.com/tensorflow/tensorflow.git|master"
  "velox|https://github.com/facebookincubator/velox.git|main"
  "llvm-project|https://github.com/llvm/llvm-project.git|main"
  "leveldb|https://github.com/google/leveldb.git|main"
  "rocksdb|https://github.com/facebook/rocksdb.git|main"
  "mytool||main"
  "d2l-tensorflow||main"
)

usage() {
  cat <<'EOF'
setup.sh - 在新机器上恢复 learn 下全部子仓库

用法:
  setup.sh            clone 全部子仓库（从你的 fork），配 upstream，切回对应分支
  setup.sh <repo>     只安装/补装指定仓库，如 ./setup.sh arrow
                      已存在的仓库自动跳过（幂等，可反复运行）

前置: 配好 GitHub SSH key（fork 走 SSH 克隆）。
大仓库（pytorch/tensorflow/velox）克隆较慢，要浅克隆可临时给 git clone 加 --depth 1。
EOF
}

setup_repo() {
  local name=$1 upstream_url=$2 branch=$3
  local repo="$LEARN_DIR/$name"
  if [ -d "$repo/.git" ]; then
    echo "跳过 ${name}（已存在）"
    return
  fi
  git clone "$FORK_BASE/$name.git" "$repo"
  (
    cd "$repo"
    if [ -n "$upstream_url" ]; then
      git remote add upstream "$upstream_url"
    fi
    if ! git checkout "$branch" 2>/dev/null; then
      echo "  注意: fork 上没有分支 ${branch}，${name} 留在默认分支" >&2
    fi
  )
  echo "✓ $name (分支 $branch)"
}

main() {
  local targets=()
  if [ $# -eq 0 ]; then
    targets=("${REPOS[@]}")
  else
    for arg in "$@"; do
      case "$arg" in
        -h|--help) usage; return ;;
      esac
      local hit=""
      for entry in "${REPOS[@]}"; do
        IFS='|' read -r n u b <<<"$entry"
        [ "$n" = "$arg" ] && hit="$entry"
      done
      if [ -z "$hit" ]; then
        echo "未知仓库: ${arg}（支持的名字见脚本内 REPOS 表）" >&2
        exit 1
      fi
      targets+=("$hit")
    done
  fi
  for entry in "${targets[@]}"; do
    IFS='|' read -r name url branch <<<"$entry"
    setup_repo "$name" "$url" "$branch"
  done
}

main "$@"
