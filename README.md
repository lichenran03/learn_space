# learn_space

个人学习空间：根目录放工具和学习脚本，各开源仓库作为**独立 git 仓库**平级放在下面（被 `.gitignore` 忽略，不进本仓库 git）。

## 目录结构

```
learn_space/
├── ccgen/              # 统一工具（进 git）
│   ├── ccgen           #   各仓库 compile_commands.json 一键生成，见 ccgen/README.md
│   └── setup.sh        #   新机器一键恢复全部子仓库
├── learn/              # 个人学习脚本（learn_matx.py、learn_tensorflow.py）
├── docker-compose.yml  # Flink 集群（jobmanager + taskmanager + sql-client）
├── .clangd             # 根目录 clangd 配置（按项目 PathMatch 隔离）
└── arrow/ brpc/ codon/ flatbuffers/ folly/ grpc/ jemalloc/
    matxscript/ muduo/ pytorch/ taskflow/ tensorflow/ velox/
    llvm-project/ leveldb/ rocksdb/ mytool/ d2l-tensorflow/
    ↑ 19 个独立 git 仓库，不在本仓库 git 里，由 setup.sh 恢复
    （d2l-tensorflow 为个人学习项目，非 fork；根目录 .venv 是指向其 .venv 的符号链接）
```

## 新机器恢复

```bash
git clone git@github.com:lichenran03/learn_space.git
cd learn_space
./ccgen/setup.sh        # clone 全部子仓库 + 配 remote + 切回各自分支
./ccgen/setup.sh arrow  # 也可单独补装某个，已存在的自动跳过
```

前提：配好 GitHub SSH key（子仓库从 fork 克隆）。

## compile_commands.json

各仓库的 cc.json 一律不进 git，需要时一键生成：

```bash
ccgen/ccgen             # 列出全部项目及现状
ccgen/ccgen brpc        # 生成/刷新（cmake 系在构建目录生成 + 根目录 symlink）
ccgen/ccgen tensorflow  # hedron + 临时补丁，生成完自动恢复仓库原状
```

详见 [ccgen/README.md](ccgen/README.md)。

## 子仓库 remote 约定

- `origin` → 自己的 fork（lichenran03/<repo>），push 用
- `upstream` → 官方仓库，`git fetch upstream` 同步上游用
