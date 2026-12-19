# semver-tool

[English](README.md) | [简体中文](README.zh-CN.md)

一个仅使用 Python 标准库的命令行工具，严格实现 [Semantic Versioning 2.0.0](https://semver.org/)。它可以解析和比较版本、对版本字符串排序，并递增发布版本号的组成部分。运行期间不访问网络。

## 环境要求

Python 3.10 或更高版本。运行时不依赖第三方库。

## 用法

```sh
python -B -m semver_tool compare 1.2.3-rc.1 1.2.3
python -B -m semver_tool sort 1.2.3 1.2.3-alpha 1.0.0
printf '1.2.3\n1.0.0\n' | python -B -m semver_tool sort
python -B -m semver_tool bump 1.2.3 patch
python -B -m semver_tool bump 2.0.0 minor --prerelease beta.1
```

`compare` 会输出稳定 JSON，其中包含原始操作数以及整数 `precedence`：`-1`、`0` 或 `1`。`sort` 每行输出一个版本，按升序排列。可将版本作为参数传入，也可通过 stdin 管道传入换行分隔的版本值；构建元数据会保留在输出中，但不影响排序顺序。优先级相同的版本保留输入顺序。

`bump` 会递增所选数字部分，将更低位部分重置为零，并移除已有的预发布和构建元数据。`--prerelease` 接受一个或多个以点分隔的 SemVer 预发布标识符，并将其追加到递增后的版本；带前导零的数字型预发布标识符会被拒绝。

解析严格遵循 SemVer 2.0.0：三个非负核心数字均不得带前导零；可选的预发布/构建标识符以点分隔，且仅包含 ASCII 字母数字和连字符；数字型预发布标识符不得带前导零。构建元数据不影响优先级。版本字段使用任意精度整数。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

采用 MIT 协议；详见 `LICENSE`。