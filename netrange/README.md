# netrange

[English](README.md) | [简体中文](README.zh-CN.md)

Offline IPv4/IPv6 CIDR calculator built on Python's `ipaddress` module. It makes no network requests and never enumerates the address space.

## Run

```sh
python -B -m netrange 192.0.2.25/24
python -B -m netrange 192.0.2.0/25 192.0.2.128/25 --collapse
python -B -m netrange 2001:db8::/64 --contains 2001:db8::7
```

IPv4 `/31` and `/32` retain all addresses as usable; wider IPv4 prefixes exclude network and broadcast addresses. IPv6 excludes the subnet-router anycast address when a prefix has more than one address. Large IPv6 sizes are arithmetic counts, not lists.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.
