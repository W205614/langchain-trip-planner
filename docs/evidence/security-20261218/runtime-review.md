# Runtime input review, 2026-12-18

## Agent

The [prior candidate](https://github.com/WangJinyangX/langchain-trip-planner/actions/runs/50083851754)
had image ID `sha256:16da9ae4905a9df9f929486a4947113255cd8188c11348951b4d3f2a4f063e5e`.
Its Debian 13 amd64 inventory records `passwd` and `login.defs`
`1:4.17.5-0+deb13u1`. The subordinate ID files were empty, btmp was
root:utmp 0660 and the login configuration hash was unchanged. The restricted
tool manifest records 114 removed entries and no remaining entries. The package
database hash participates in this manifest, so installation of any rebuilt
package requires new evidence from the final filesystem.

The retained `perl-base 5.40.1-6+deb13u1` file list has SHA-256
`4bd6abff4e3c6268ab8541d8f335e7899506dd6522f41db5d549caa6eb7d44de`.
Its only File::Path file in that filesystem was
`/usr/lib/x86_64-linux-gnu/perl-base/File/Path.pm`. Module::Load was absent.
The final application image checks the original module digest and removes
that unused file after account creation. Keep dpkg metadata, enforce absent
interpreters and modules in the runtime test, and verify the exact package,
file list and paths against the exported filesystem. These conditions apply
only to this image.

The [SQLite rebuild](../../../backend/security/sqlite-backport/README.md) retains
the original Debian series and includes the upstream FTS5 and recovery changes.
The local amd64 package installed in an isolated Debian 13 test. Verification
with all package paths included passed, including checksums and dynamic linkage.
The rebuilt ELF was mounted read-only in the earlier Agent image to run the
FTS5 prefix, integrity and native consumer tests without networking. Both tests
passed. The shell package is absent and the shared library has no
`sqlite3_recover` export. The prior application execution-path restrictions
and zipfile exclusion still apply.

## Alpine

The [shared input](../../../deploy/images/busybox-backport/README.md) matches
all 86 files from the pinned Alpine r35 tree, including its wget fix. The
isolated build completed and the four local HTTP tests passed. The upstream
suite also printed a non-blocking date-timezone failure for
`1999-1-2 3:4:5Z`. The official r35 package and rebuilt package both returned
status 1 for this input. No date behavior or test was changed.

A cached builder supplied the three signed packages to the receiver's pinned
Python base. Its pre-OpenSSL package listing also showed apk-tools and libapk
3.0.12-r0, libffi 3.8.3-r0 and xz-libs 5.8.5-r0. The final image still has to
match its full APK inventory, architecture, OpenSSL and CPython evidence.
All raw scan results and all existing failure conditions remain required.
