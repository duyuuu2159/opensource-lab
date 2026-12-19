# rename-plan

[English](README.md) | [简体中文](README.zh-CN.md)

预览单个目录中直接文件的文件名更改计划。本程序绝不执行重命名；在执行计划前会报告冲突。

## 运行

```powershell
python -m rename_plan C:\data --prefix archived- --suffix -old
```

前缀和后缀会应用于完整文件名，包括扩展名。现有目标会进行不区分大小写的比较；若计划存在冲突，程序以状态码 `1` 退出。

## 测试

```powershell
python -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。依据仓库 MIT 许可证授权。
