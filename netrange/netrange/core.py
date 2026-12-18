"""Network summaries based on Python's ipaddress module."""
from ipaddress import collapse_addresses, ip_address, ip_network


def describe_network(value):
    network = ip_network(value, strict=False)
    last = network[-1]
    if network.version == 4 and network.prefixlen < 31:
        first_usable = network.network_address + 1
        last_usable = network.broadcast_address - 1
    elif network.version == 4 or network.num_addresses == 1:
        first_usable = network.network_address
        last_usable = last
    else:
        first_usable = network.network_address + 1
        last_usable = last
    return {
        "cidr": network.with_prefixlen,
        "family": f"IPv{network.version}",
        "prefix_length": network.prefixlen,
        "network_address": str(network.network_address),
        "last_address": str(last),
        "address_count": network.num_addresses,
        "first_usable": str(first_usable),
        "last_usable": str(last_usable),
    }


def run_query(values, collapse=False, contains=None):
    networks = [ip_network(value, strict=False) for value in values]
    if collapse:
        networks = list(collapse_addresses(networks))
    address = ip_address(contains) if contains is not None else None
    return {
        "networks": [describe_network(network) for network in networks],
        "contains": (any(address in network for network in networks) if address is not None else None),
    }
