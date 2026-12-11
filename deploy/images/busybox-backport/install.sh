#!/bin/sh
set -eu
package_dir=/tmp/trip-busybox/packages
key_dir=/tmp/trip-busybox/keys
# Alpine r32 only changes the httpd OpenRC service in busybox-extras.
if apk --no-network info -e busybox-extras > /dev/null; then
    printf '%s\n' 'BusyBox backport requires a runtime without busybox-extras' >&2
    exit 1
fi
if ! apk --no-network info -e 'busybox=1.37.0-r31' > /dev/null \
    && ! apk --no-network info -e 'busybox=1.37.0-r32' > /dev/null; then
    printf '%s\n' 'BusyBox backport requires the reviewed Alpine r31 or r32 package' >&2
    exit 1
fi
# This transaction uses only signed local packages and the installed package database.
apk --repositories-file /dev/null --keys-dir "$key_dir" add --no-network --no-cache "$package_dir"/*.apk
mkdir -p /usr/local/share/tripplanner/busybox-backport
cp /tmp/trip-busybox/provenance/* /usr/local/share/tripplanner/busybox-backport/
sha256sum /bin/busybox /usr/bin/ssl_client > /usr/local/share/tripplanner/busybox-backport/runtime-sha256.txt
apk --no-network info -e 'busybox=1.37.0_p20261110-r0' > /dev/null
