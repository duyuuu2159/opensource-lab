# 贡献指南

[English](CONTRIBUTING.md) | [简体中文](CONTRIBUTING.zh-CN.md)

仓库顶层的每个项目都独立打包、独立测试。除非项目 README 明确记录变更，否则运行时依赖保持为 Python 标准库。

## 提交拉取请求之前

1. 在对应项目目录中开发，为行为变更新增测试。
2. 使用 `python -B -m unittest discover -s tests -v` 运行该项目的测试。
3. 在仓库根目录使用 `python -B scripts/test_all.py` 运行标准库工具测试。
4. 命令行为或输出变化时，同步更新项目的英文和中文 README。

测试产物与临时文件应保存在 `.artifacts/`，或测试总控脚本配置的临时目录。

所有项目均采用 MIT 协议。将项目单独发布时，保留该项目目录中的 `LICENSE` 文件。

改动 kits/ 时，还要运行 **python -B scripts/test_kits.py**，环境要求见首页。
