# netrange

[English](README.md) | [简体中文](README.zh-CN.md)

基于 Python `ipaddress` 模块构建的离线 IPv4/IPv6 CIDR 计算器。不发起网络请求，也不会枚举地址空间。

## 运行

```sh
python -B -m netrange 192.0.2.25/24
python -B -m netrange 192.0.2.0/25 192.0.2.128/25 --collapse
python -B -m netrange 2001:db8::/64 --contains 2001:db8::7
```

IPv4 `/31` 和 `/32` 会将所有地址保留为可用地址；更宽的 IPv4 前缀会排除网络地址和广播地址。对于包含多个地址的 IPv6 前缀，会排除子网路由器任播地址。大型 IPv6 网段的地址数量通过算术计算，不会列出地址清单。

## 测试

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+；仅使用标准库。依据仓库 MIT 许可证授权。
