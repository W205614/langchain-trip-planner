# Agent manifest review, 2026-12-18

The [candidate scan](https://github.com/WangJinyangX/langchain-trip-planner/actions/runs/50220306970/job/154885976336)
for `85dda640521e03a6a3f0d7bfc9d6943dbdc6d2d5` verified its revision and runtime
constraints. The original scan did not pass. The updated dpkg database changed
the restricted tool manifest digest and 72 matches lost their prior binding.

| Measured artifact | SHA-256 |
| --- | --- |
| GitHub artifact 17193926822 | `845636475ed88f4ae4c624d3dba5efaef4a49c0512d31fc5e338edaa596d2fc8` |
| Agent image ID | `7cf8ea509f37dcb0e7dbc260ff02bc01fe64759de3681c1ba62c77852d369e24` |
| /var/lib/dpkg/status | `3c3cce228ea815839efa88c00a745fa604896dd1b1c0b5697cdc5931e575e76e` |
| /usr/local/share/tripplanner/restricted-runtime-tools.json | `e5c2f502a6ead22b231d96d74130be0cdd98c6452c026ac5f4869fd733f01903` |
| libsqlite3.so.3.54.1 | `ad48eeb7433c88ca755e51748886ee7feead0470e52dfb7bda08a51e4ec8333d` |

The exported root filesystem independently matched these three file digests.
Compared with the [prior review](runtime-review.md), the only package version
difference was libsqlite3-0 3.54.1-2 to 3.54.1-2+trip1. Only
`package_database_sha256` changed within the manifest. It still reports 114
removed entries and no remaining entries. Both Perl modules, the Perl
interpreters and the SQLite command-line shell were absent. The native ABI
tests ran in the actual image.

Replaying all 235 original matches against this inventory with the measured
manifest binding left no unresolved findings. This replay preserves all raw
findings. The final revision must independently pass its fresh scan.
