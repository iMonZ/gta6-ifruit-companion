# Source inside a subshell. Pass the repository and target directories.
ifruit_remap_build_paths() {
    local flags mapping
    # Apply the same mappings to dependencies and to the cdylib. Cargo's
    # encoded form keeps each mapping intact even in a path with spaces.
    flags=${CARGO_ENCODED_RUSTFLAGS-${RUSTFLAGS:-}}
    if [[ ! -v CARGO_ENCODED_RUSTFLAGS ]]; then
        flags=${flags// /$'\x1f'}
    fi
    for mapping in "$HOME=/builder" "${CARGO_HOME:-$HOME/.cargo}=/cargo" "$1=/ifruit" "$2=/target"; do
        flags+=${flags:+$'\x1f'}"--remap-path-prefix=$mapping"
    done
    export CARGO_ENCODED_RUSTFLAGS="$flags"
}
