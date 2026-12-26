#!/usr/bin/env bash
# Everything Nolan needs on a bare Ubuntu 24.04: Blender, on PATH, and the libraries it links to.
#
#   bash tools/cloud/setup.sh          # as root or with sudo: CI, a cloud session
#   bash tools/cloud/setup.sh --user   # no root: all under $HOME, the packages only named
#
# CI runs it (.github/workflows/ci.yml), so does a cloud environment before a session starts, on its
# own and with no checkout around it (README.md, *Cloud sessions*), and so does the session's hook
# (.claude/hooks/session-start.sh). It checks before it acts: a second run takes about a second.
# This is the one place that says which Blender Nolan runs on.
set -uo pipefail

# main() is read whole before it runs: a copy cut short while it was piped into bash does nothing.
main() {
    local version=5.2.0
    # from https://download.blender.org/release/Blender5.2/blender-5.2.0.sha256
    local sha256=96f6c181a30f4950607839dc84d42a354b250d8a0231b098b59b7bc69c351c48
    # what Blender links against even with no window
    local packages=(libxxf86vm1 libxfixes3 libxi6 libxkbcommon0 libxrender1 libgl1 libegl1 libsm6 libice6)

    local user=0 sudo=() home=${HOME:-/root} failed=0
    case "${1:-}" in
        "") ;;
        --user) user=1 ;;
        *) echo "setup: unknown option $1; the only one is --user" >&2; return 2 ;;
    esac
    [ "$user" -eq 1 ] || [ "$(id -u)" -eq 0 ] || sudo=(sudo)
    local store=$home/blender bin=/usr/local/bin       # CI caches ~/blender
    [ "$user" -eq 0 ] || bin=$home/.local/bin

    if [ "$user" -eq 1 ]; then
        echo "setup: packages  skipped; with root: apt-get install -y ${packages[*]}"
    else
        step packages install_packages || failed=1
    fi
    step blender install_blender || failed=1
    return "$failed"
}

# `step NAME FUNCTION`: run it, and say in one line how it went and how long it took.
step() {
    local start=$SECONDS out status=ok
    out=$("$2" 2>&1) || status=FAILED
    [ "$status" = FAILED ] || out=${out##*$'\n'}      # apt chats; the last line is the step's own
    printf 'setup: %-9s %s in %ss: %s\n' "$1" "$status" $((SECONDS - start)) "$out"
    [ "$status" = ok ]
}

install_packages() {
    if dpkg -s "${packages[@]}" >/dev/null 2>&1; then echo "already there"; return; fi
    # an update that fails on one unreachable list can still leave every list these need
    "${sudo[@]}" apt-get update -qq >/dev/null || true
    "${sudo[@]}" env DEBIAN_FRONTEND=noninteractive \
        apt-get install -y -qq --no-install-recommends "${packages[@]}" >/dev/null \
        || { echo "run: apt-get update && apt-get install -y ${packages[*]}"; return 1; }
    echo "installed"
}

install_blender() {
    if runs; then echo "$version already there"; return; fi
    [ -x "$store/$version/blender" ] || download || return 1
    "${sudo[@]}" mkdir -p "$bin" && "${sudo[@]}" ln -sfn "$store/$version/blender" "$bin/blender" || return 1
    runs || { echo "$bin/blender is not a Blender $version that starts:"; "$bin/blender" --version; return 1; }
    echo "$version at $bin/blender"
}

runs() {
    local said
    said=$("$bin/blender" --version 2>/dev/null) || return 1
    [[ "$said" == "Blender $version"* ]]
}

# The folder gets its name last, so one that has it is whole.
download() {
    local url=https://download.blender.org/release/Blender${version%.*}/blender-$version-linux-x64.tar.xz
    local part
    mkdir -p "$store" && part=$(mktemp -d "$store/part.XXXXXX") || return 1
    # a stalled download ends well inside the ten minutes a session's hook may take
    if ! timeout 300 curl -sSfL --retry 3 -o "$part/archive" "$url"; then
        echo "could not download $url within 5 minutes; a cloud environment must allow the domain download.blender.org" \
             "(README.md, Cloud sessions)"
    elif ! echo "$sha256  $part/archive" | sha256sum -c --status; then
        echo "$url does not match its published sha256; nothing was installed"
    elif mkdir "$part/blender" && tar -xJf "$part/archive" --strip-components=1 -C "$part/blender" \
        && mv -T "$part/blender" "$store/$version"; then
        rm -rf "$part"
        return 0
    fi
    rm -rf "$part"
    return 1
}

main "$@"
