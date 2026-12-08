#!/usr/bin/env bash
set -euo pipefail

sdk=$1
node=$2
output=$3
source=$4
shift 4

toolchain="$sdk/ndk/27.2.12479018/toolchains/llvm/prebuilt/linux-x86_64/bin"
for abi; do
    case "$abi" in
        armeabi-v7a) target=armv7a-linux-androideabi ;;
        arm64-v8a) target=aarch64-linux-android ;;
        x86_64) target=x86_64-linux-android ;;
    esac
    mkdir -p "$output/$abi"
    cp "$node/bin/$abi/libnode.so" "$output/$abi/"
    cp "$toolchain/../sysroot/usr/lib/${target/armv7a/arm}/libc++_shared.so" "$output/$abi/"
    "$toolchain/clang++" --target="${target}23" -fPIC -shared \
        -Wl,-z,max-page-size=16384 -I"$node/include/node" \
        "$source" -L"$output/$abi" -lnode -o "$output/$abi/libopenwii.so"
done
