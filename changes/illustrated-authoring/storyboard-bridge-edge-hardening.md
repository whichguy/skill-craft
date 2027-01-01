---
bump: patch
---
Enforce canonical XML SVG tag casing (root `<svg>` and camelCase descendants) in `storyboard_bridge.py`, close a `..` symlink traversal bypass in write-target validation (`_check_no_symlink_components`), and fix false-positive rejections on quoted semicolons and CSS comments in inline `style` attributes.
