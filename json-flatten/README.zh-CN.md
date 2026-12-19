# json-flatten

[English](README.md) | [简体中文](README.zh-CN.md)

使用 [JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901) 将 JSON 文档展开为确定性的 JSON Lines 记录。每行包含一个 `path` 和一个 `value`。

## 运行

```sh
python -B -m json_flatten document.json
cat document.json | python -B -m json_flatten -
json-flatten document.json
```

对象成员按排序后的键遍历；数组成员保留原始顺序，并使用从零开始的索引。Pointer token 将 `~` 转义为 `~0`，将 `/` 转义为 `~1`。根标量使用空路径。空对象和数组会作为叶值输出。Unicode 直接以 UTF-8 JSONL 写出。输入文件以只读方式打开，并接受 UTF-8 BOM。

重复的对象键以及非标准的 `NaN`/`Infinity` 常量会被视为无效 JSON 并拒绝。解析错误、文件错误和无效 UTF-8 返回退出状态 `2`；格式错误的输入不会产生部分 JSONL 输出。工具只写标准输出，不发出网络请求。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；运行时仅使用标准库。采用 `LICENSE` 中的 MIT 许可。