<img src="./docs/duyu-cover.webp" width="100%" alt="源码打包">

# ShoalPack · 离线源码合订工具

[English](README.md)　·　**[从两个小工具开始](#start-here)**　·　[项目目录](https://github.com/duyuuu2159/duyuuu2159/blob/main/PROJECTS.zh-CN.md)

在合集的 **kits/shoalpack/** 目录中运行下文命令。

Python 3.11 及以上 · MIT · 运行时无第三方依赖

交付一组 Git 仓库时，接收人不必逐个下载、解压和整理。ShoalPack 保留每个项目的源码和许可证，生成可搜索的中英双语目录。第二次交付时，可直接比较两份 ZIP，查看哪些文件、内容或执行权限发生了变化。

![用 30 个本地仓库实测生成的索引](docs/desktop-zh-CN.png)

<a name="start-here"></a>

## 从两个小工具开始

运行 `shoalpack verify tools.zip --lang zh` 时，终端会显示项目数、源码文件数、总体积和中文说明覆盖数。追加 `--expect` 和发布者提供的完整 ZIP 的 SHA-256 可核对文件是否一致。所有子命令的中文提示都写到标准错误流，标准输出仍可重定向为 JSON。核验通过不代表源码已经过安全审计。

在本源码目录安装，构建需要 setuptools 77 或更高版本。如果已经拿到 wheel，可改用 `python -m pip install --no-index 安装包.whl`。有便携版时无需安装，把下列命令中的 `shoalpack` 换成 `python shoalpack.pyz` 即可。

```sh
python -m pip install .
shoalpack demo -o pocket.zip
shoalpack verify pocket.zip
python -m zipfile -e pocket.zip pocket
python pocket/sources/minute-dial/dial.py 3672
# 1:01:12
```

打开 `pocket/index.html`，按 `/` 搜项目名或提交号，Esc 清空。可切换中英文，按体积或文件数排序。内置两个小程序，可在没有 Git 的机器上生成样包；[集成测试](tests/test_demo.py) 会从源文件重建这两个提交，核对提交号。请解压至新目录，只运行自己信任的代码。

## 交付真实仓库

```sh
shoalpack take ../artist-tools --name brushes -o brushes.zip
shoalpack take ../sound-lab --name synth -o synth.zip
shoalpack pack brushes.zip synth.zip --title "创作工具合集" -o studio.zip
shoalpack verify studio.zip
shoalpack diff previous.zip studio.zip
```

| 命令 | 输入与结果 |
|---|---|
| `take` | 在可信、本地对象完整的 Git 仓库根目录导出固定的 HEAD。支持 `export-ignore`，不带暂存、工作区和未跟踪改动。拒绝子模块。需要支持 `ls-tree --format` 的 Git，请先了解仓库配置的自定义过滤器。 |
| `pack` | 接受 `take` 输出，也接受 `git archive --format=zip --prefix=brushes/ -o brushes.zip HEAD`。每包须只有一个项目目录，含非空的 `README.md` 和 `LICENSE`。ZIP 注释是完整的 40 或 64 位小写十六进制提交号。目录名须以英文字母或数字开头，可含点、短横线、下划线，最长 64 字符。 |
| `verify` | 从源码成员重新生成清单、索引和校验和并比对。加 `--expect` 和从可信渠道取得的 64 位 SHA-256 可核对整包。**校验和与提交号都不是签名**，不能证明作者身份、许可合规或内容不含私密数据。 |
| `diff` | 校验两包后列出增删项目、提交变更、文件增删及内容或执行位变化。只改合集标题不算源码变化。移动按一次删除和一次新增计算。 |

正常结果以 UTF-8 JSON 写至标准输出。退出码 0 为成功或无差异，1 为发现差异，2 为输入或操作错误。输出必须使用已有目录下的新 ZIP 文件名，所在卷需支持硬链接。发布时不会替换已有文件。

## 包内结构与边界

```text
index.html          中英双语离线索引
README.md           不使用浏览器时也可读的目录
MANIFEST.json       项目元数据与逐个源文件的 SHA-256
SHA256SUMS          除自身以外所有文件的校验和
sources/<项目名>/   实际源文件，不套 ZIP
```

只接收未压缩或 DEFLATE 格式。保留原始内容和执行标记，权限统一为 0755 或 0644，不保留空目录、时间戳、其他权限和 Git 历史。仅允许 NFC 路径；拒绝大小写冲突、链接、加密成员、设备名、`.git`、`.env`、`.venv`、`__pycache__`、`node_modules` 等。这是可移植性检查，不是隐私扫描器。分享前仍需审阅内容。

最多 160 个项目，成品含元数据不超过 20,000 个文件、单文件 32 MiB、展开后合计 160 MiB。单个输入 ZIP 最大 176 MiB、25,000 个成员。路径含 `sources/` 最长 220 字符，每段最多 160 个 UTF-8 字节。工具在内存中处理文件，使用固定时间戳和排序；同一 Python 与 zlib 工具链下，相同输入和标题可复现相同字节。不同版本的压缩结果可能有别。索引也会被校验，请保留交付时使用的工具版本。

## 开发

```sh
python -m unittest discover -s tests -v
python -m zipapp src -m "shoalpack.cli:main" -o shoalpack.pyz -c
```

安装项目并准备好 Git 后运行测试。另可安装 Playwright Core，设置 `BROWSER_EXE` 指向 Chromium 浏览器，运行 `node tests/browser.cjs pocket .qa`。检查全部本地链接、键盘、排序、中英文和 19 种视口，不依赖 HTTP 服务。[查看手机效果](docs/phone-zh-CN.png)。

ShoalPack 使用 MIT 许可。合集内各项目仍遵循自己的许可证。

---

接着逛　·　[RepoMeter](https://github.com/duyuuu2159/opensource-lab/tree/main/kits/repometer) — 仓库体积
