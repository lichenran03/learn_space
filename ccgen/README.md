# ccgen — 各学习仓库的 compile_commands.json 统一生成器

原则：**所有子仓库保持零改动**。生成方式集中在 ccgen/ 里，换机器 clone 本仓库后即可恢复全部生成能力；各仓库里的 compile_commands.json 一律不进 git。

## 用法

```bash
ccgen                 # 列出全部项目及现状
ccgen brpc            # 生成/刷新 brpc 的 compile_commands.json
ccgen tensorflow      # 临时打补丁 → bazel 生成 → 自动恢复仓库原状
ccgen tensorflow -n   # dry-run，只看将执行的命令
ccgen tensorflow --keep  # 生成后不恢复补丁（调试用）
```

## 各项目生成方式

| 项目 | 方式 |
|------|------|
| brpc / muduo / taskflow / flatbuffers / codon / matxscript | `cmake -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON`（已有缓存则复用原配置重跑），仓库根放相对 symlink |
| folly / grpc | 同上，构建目录为 `_build/` |
| arrow | 源码在 `cpp/`，构建目录 `cpp/build/`；首次建议加选项如 `-DARROW_COMPUTE=ON -DARROW_PARQUET=ON`，见下"首次生成" |
| velox | 顶层 CMakeLists.txt，构建目录 `build/`；依赖较多，见下 |
| pytorch | 顶层 CMakeLists.txt（主要面向 FB 内部源码树），见下 |
| jemalloc | `ccgen/jemalloc/gen_compile_commands.py`，不跑 configure/make 直接仿写 autotools 的模板替换生成 |
| tensorflow | hedron [bazel-compile-commands-extractor] + 本目录补丁，详见下 |

## tensorflow 的临时补丁机制

hedron extractor 是 bazel target，其定义必须出现在仓库的 `BUILD` / `WORKSPACE` 里，无法从外部注入。因此：

- `ccgen/tensorflow/BUILD_WORKSPACE.patch`：对 BUILD/WORKSPACE 的完整改动（refresh_compile_commands target + hedron 依赖声明）
- `ccgen tensorflow` 流程：检查 BUILD/WORKSPACE 干净 → `git apply` 补丁 → `bazel build //:refresh_compile_commands` → 运行 `run_refresh.py`（含对 rules_cc header action 的 patch）→ `git checkout -- BUILD WORKSPACE` 恢复
- 若上游更新导致 `git apply` 失败：先手动把这两段改动加回去（参考 patch 文件内容），生成后执行
  `cd tensorflow && git diff BUILD WORKSPACE > ../ccgen/tensorflow/BUILD_WORKSPACE.patch` 更新补丁，再恢复工作区

配套文件：

- `tensorflow/run_refresh.py` — 包装 hedron 的刷新脚本，修补 TF rules_cc 的 header-only action
- `tensorflow/sweep_missing.py` — 对 cc.json 全量 `-fsyntax-only` 扫描，收集缺失头文件，用于定位需要补 `bazel build` 的 target（用法见文件头注释，从 tensorflow 根目录运行）
- learn 根目录 `.clangd` — 补 `-Iexternal/com_google_protobuf/src`（bazel 只在真实编译时物化 `_virtual_includes`，aquery 提取不到），用 `PathMatch` 限定只对 tensorflow 生效

## 首次生成（未跑过 configure 的项目）

- **arrow**：`cmake -S cpp -B cpp/build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON` 可直接生成；想覆盖更多模块加 `-DARROW_COMPUTE=ON -DARROW_PARQUET=ON -DARROW_DATASET=ON` 等（仅 configure 即可产出 cc.json，不必完整编译）
- **velox**：依赖（fmt/folly/glog 等）需先就位，官方推荐 `scripts/setup-<os>.sh` 安装；configure 失败时先按官方 README 准备环境
- **pytorch**：开源构建流程是 `python setup.py build`；顶层 CMakeLists.txt 单独 configure 可能缺依赖，失败时可先跑一次 `python setup.py build` 让 `build/` 目录就绪后再用 ccgen 刷新
- **codon / matxscript**：依赖子模块先 `git submodule update --init`

## 新机器一键恢复

learn_space 只包含 ccgen 工具和配置，子仓库目录本身不在 git 里。换机器时：

```bash
git clone git@github.com:lichenran03/learn_space.git
cd learn_space
./ccgen/setup.sh          # clone 全部子仓库（从你的 fork）+ 配 upstream + 切回对应分支
./ccgen/setup.sh arrow    # 也可以只补装某个仓库，已存在的自动跳过
```

子仓库全部从 fork 克隆（需先配好 GitHub SSH key），官方仓库地址自动配成 `upstream`。大仓库（pytorch/tensorflow/velox）克隆较慢，想浅克隆可临时给脚本里的 git clone 加 `--depth 1`。

## git remote 约定（各子仓库）

- `origin` → 自己的 fork（lichenran03/<repo>）
- `upstream` → 官方仓库，`git fetch upstream` 同步上游用

[hedron bazel-compile-commands-extractor]: https://github.com/hedronvision/bazel-compile-commands-extractor
