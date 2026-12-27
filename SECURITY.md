# Security Policy

## Scope

bverify backs up a directory and verifies the backup by restoring and re-hashing it. It reads the source read-only
and writes only to the store and the restore destination you give it.

## Handling of data

Backups contain whatever is in the source, which may be sensitive. bverify stores data only where you point it (a
local store directory) and does not encrypt it at rest — treat the store as being as sensitive as the source, and
layer encryption and access control with your own tooling.

## Reporting a vulnerability

If you find a security issue in bverify itself, please open a private security advisory on the GitHub repository
rather than a public issue. Include the version, how to reproduce it, and the impact. You will get an initial
response within a few days.

## Supported versions

The latest released version on the default branch is supported.
