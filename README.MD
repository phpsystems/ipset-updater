IP-Set Updater
==============

Update Proxmox IPSet via the commandline.

See the [blog post](https://blog.php-systems.com/using-kestra-to-update-a-proxmox-ipset-with-a-python-script)  here for more details.

This script does not create an IPset if one doesn't already exist. This script is to update existing IPSet rules without upsetting the firewall. The IPset needs to be referenced in the firewall already for this script to be of value.

Requirements
------------

All requirements are listed in requirements.txt. To install them run:

`pip install -r ./requirements.txt`


Usage
=====

usage: ipset-updater.py [-h] [--dry-run] [-v] [-q] ipset_name cidr_file

Update a Proxmox cluster firewall ipset from a CIDR list (idempotent).

positional arguments:
  ipset_name     Name of the ipset
  cidr_file      File containing CIDRs

options:
  -h, --help     show this help message and exit
  --dry-run      Show planned changes without applying them
  -v, --verbose  Enable verbose output
  -q, --quiet    Suppress all output except errors


The ipset_name should be the name of an existing IPSet. 
The cidr_file should only contain IPs and ranges in CIDR format, one CIDR per line.



