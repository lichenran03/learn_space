# 给 codon 的 cmake generate 阶段提供 omp target。
# codon 官方依赖 exaloop 定制 LLVM 的 OpenMP 导出 target(omp)，brew llvm 无此导出;
# 本 stub 仅用于生成 compile_commands.json(不真正链接)，指向 brew llvm 的 libomp 即可。
if(NOT TARGET omp)
  add_library(omp SHARED IMPORTED GLOBAL)
  set_target_properties(omp PROPERTIES
    IMPORTED_LOCATION "/opt/homebrew/opt/llvm/lib/libomp.dylib")
endif()
