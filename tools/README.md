# tools — 本地工具链（不入库）

便携版 Blender 4.5 LTS 安装在这里，由流水线自动管理：

```bash
python pipeline/build.py assets/cyber-cat --download-blender
```

`pipeline/blender/ensure.py` 从 blender.org 下载官方包，**SHA-256 与官方校验和比对通过后**才解压安装。
查找顺序：`--blender` 指定的可执行文件 → PATH 上的 `blender` → `tools/blender*/`。

`blender-config/` 是流水线自己的 Blender 偏好目录（`BLENDER_USER_CONFIG`），不会动用户本人的配置。

本目录内容（安装包、解压目录、校验和、偏好）全部 gitignored；仓库只保留这份说明。
没有 Blender 时模型照样完整构建，只是跳过 `card.blend` 与渲染图（`--no-blender`）。