#!/usr/bin/env python3
import os
import sys
import argparse
import ipaddress
from proxmoxer import ProxmoxAPI
from dotenv import load_dotenv


EXIT_SUCCESS = 0
EXIT_USAGE_ERROR = 1
EXIT_ENV_ERROR = 2
EXIT_FILE_ERROR = 3
EXIT_CIDR_ERROR = 4
EXIT_PROXMOX_ERROR = 5


def log(message, verbose=False, quiet=False, error=False):
    """Handles output based on verbosity/quiet settings."""
    if quiet and not error:
        return
    if verbose or (not quiet and not verbose):
        print(message, file=sys.stderr if error else sys.stdout)


def validate_cidrs(cidrs):
    """Ensure all strings are valid IPv4/IPv6 CIDRs."""
    invalid = []
    for cidr in cidrs:
        try:
            ipaddress.ip_network(cidr, strict=False)
        except ValueError:
            invalid.append(cidr)
    return invalid


def main():
    parser = argparse.ArgumentParser(
        description="Update a Proxmox cluster firewall ipset from a CIDR list (idempotent)."
    )
    parser.add_argument("ipset_name", help="Name of the ipset")
    parser.add_argument("cidr_file", help="File containing CIDRs")
    parser.add_argument(
        "--dry-run", action="store_true", help="Show planned changes without applying them"
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable verbose output"
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="Suppress all output except errors"
    )

    args = parser.parse_args()

    if args.verbose and args.quiet:
        print("Error: -v and -q cannot be used together.", file=sys.stderr)
        sys.exit(EXIT_USAGE_ERROR)

    # Load environment variables
    load_dotenv()

    pm_host = os.getenv("PROXMOX_HOST")
    pm_user = os.getenv("PROXMOX_USER")
    pm_token_name = os.getenv("PROXMOX_TOKEN_NAME")
    pm_token_value = os.getenv("PROXMOX_TOKEN_VALUE")

    if not all([pm_host, pm_user, pm_token_name, pm_token_value]):
        log("Missing required environment variables in .env file", error=True, quiet=args.quiet)
        sys.exit(EXIT_ENV_ERROR)

    # Load CIDRs and deduplicate/sort
    try:
        cidrs = sorted(set(line.strip() for line in open(args.cidr_file) if line.strip()))
    except FileNotFoundError:
        log(f"Error: File {args.cidr_file} not found", error=True, quiet=args.quiet)
        sys.exit(EXIT_FILE_ERROR)

    # Validate CIDRs
    invalid_cidrs = validate_cidrs(cidrs)
    if invalid_cidrs:
        log(f"Error: Invalid CIDR entries found: {invalid_cidrs}", error=True, quiet=args.quiet)
        sys.exit(EXIT_CIDR_ERROR)

    if len(cidrs) < 4:
        log("Error: CIDR list must have at least 4 entries", error=True, quiet=args.quiet)
        sys.exit(EXIT_CIDR_ERROR)

    # Connect to Proxmox API
    try:
        proxmox = ProxmoxAPI(
            pm_host,
            user=f"{pm_user}@pve",
            token_name=pm_token_name,
            token_value=pm_token_value,
            verify_ssl=False,
        )
    except Exception as e:
        log(f"Error connecting to Proxmox: {e}", error=True, quiet=args.quiet)
        sys.exit(EXIT_PROXMOX_ERROR)

    try:
        # Fetch existing ipset entries
        existing_entries = proxmox.cluster.firewall.ipset(args.ipset_name).get()
        existing_cidrs = sorted(set(e["cidr"] for e in existing_entries))

        # Compute idempotent diff
        to_remove = sorted(set(existing_cidrs) - set(cidrs))
        to_add = sorted(set(cidrs) - set(existing_cidrs))

        if not args.quiet:
            log(f"Cluster ipset: {args.ipset_name}", verbose=args.verbose, quiet=args.quiet)
            log(f"Existing entries ({len(existing_cidrs)}): {existing_cidrs}", verbose=args.verbose, quiet=args.quiet)
            log(f"New entries ({len(cidrs)}): {cidrs}", verbose=args.verbose, quiet=args.quiet)

            if args.verbose or args.dry_run:
                log("\nPlanned changes:", verbose=True, quiet=args.quiet)
                log(f"  To remove ({len(to_remove)}): {to_remove}", verbose=True, quiet=args.quiet)
                log(f"  To add    ({len(to_add)}): {to_add}", verbose=True, quiet=args.quiet)

        if args.dry_run:
            log("Dry-run mode enabled — no changes will be made.", verbose=True, quiet=args.quiet)
            sys.exit(EXIT_SUCCESS)

        # Remove CIDRs no longer needed
        for cidr in to_remove:
            log(f"Removing {cidr} from ipset {args.ipset_name}...", verbose=True, quiet=args.quiet)
            proxmox.cluster.firewall.ipset(args.ipset_name, cidr).delete()

        # Add new CIDRs
        for cidr in to_add:
            log(f"Adding {cidr} to ipset {args.ipset_name}...", verbose=True, quiet=args.quiet)
            proxmox.cluster.firewall.ipset(args.ipset_name).post(cidr=cidr)

        log("Idempotent update completed.", verbose=True, quiet=args.quiet)
        sys.exit(EXIT_SUCCESS)

    except Exception as e:
        log(f"Error interacting with Proxmox: {e}", error=True, quiet=args.quiet)
        sys.exit(EXIT_PROXMOX_ERROR)


if __name__ == "__main__":
    main()



