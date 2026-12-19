# Image pipeline snapshot

These seven source and build files come from Rattle Image under its included MIT license. Assets, adapters outside Rattle and development dependencies are omitted. This folder is pinned to the accompanying build record.

The local Linux x86-64 check used Bazel 9.3.1, upstream Rattle revision `3237c1496bb7566637d2bacf51c67d8c984d4e56` and the community prebuilt compiler from rattle-tools/rattle-toolchain 0.1.0. The build reported success for these targets.

```sh
bazel --batch --output_base=/opt/checks build --keep_going //kernels:image_kernels //native:image_pipe
```

The output directory was specific to the test environment. The original log is [image-bazel.log](image-bazel.log). Its recorded hashes are useful for identifying the files observed in that run.

| Item | SHA-256 |
| --- | --- |
| Lens source snapshot | `a72c0454689c10946ad5a020a0b8aa14dc76c3f421f60268f8db0f1b1cc3406a` |
| Native executable | `5da683258cb368b96c1858a163dcb510f0256e316854c4766a942943eaa9f37d` |
| Kernel theorem file | `5d6da4e98f114a50bdca05305af4619abdd4fb3216097745d1ec78cf33473ce7` |

Lens checks the source digest while generating the example. The compiler log contains target-level observations only. Build status cannot certify individual inferred links or the JavaScript image editor. Use the trusted original checkout and its toolchain instructions for native reproduction.
