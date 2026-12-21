#!/usr/bin/env bash
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
: "${SDK:?Set SDK to an installed PerfectHash OnlineCore prefix}"
: "${PH:?Set PH to the examples/string-prefix-perfecthash directory}"
if [[ ! -e google/cpp/CMakeLists.txt ]]; then
    ref=48eba20d8b96f304d59d0a0f268949cb68b1103f
    curl -LfSs "https://codeload.github.com/google/libphonenumber/tar.gz/$ref" -o google.tar.gz
    echo "cb35d453513f7a71485ad34dc58021140465d049b5fd42f7c21eafef6d5338d9  google.tar.gz" | sha256sum -c -
    mkdir -p google
    tar -C google -xzf google.tar.gz --strip-components=1
fi
cmake -S google/cpp -B build -GNinja -DCMAKE_CXX_STANDARD=17 \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=-march=native \
    -DUSE_BOOST=OFF -DUSE_STDMUTEX=ON -DREGENERATE_METADATA=OFF \
    -DBUILD_TESTING=OFF -DBUILD_SHARED_LIBS=OFF
cmake --build build --parallel "${JOBS:-4}" --target geocoding phonenumber

# Recompile the offline geocoder with just its class name, include
# guard, map type and includes changed. Leave the stock source alone.
source_dir=google/cpp/src/phonenumbers/geocoding
for map in Ph Numeric; do
    for ext in h cc; do
        sed -e "s/PhoneNumberOfflineGeocoder/${map}Geocoder/g" \
            -e "s/PHONENUMBER_OFFLINE_GEOCODER/${map}_GEOCODER/g" \
            -e "s@phonenumbers/geocoding/phonenumber_offline_geocoder.h@${map}Geocoder.h@g" \
            -e "s@phonenumbers/geocoding/area_code_map.h@Maps.hpp@g" \
            -e "s/\bAreaCodeMap\b/${map}Map/g" \
            "$source_dir/phonenumber_offline_geocoder.$ext" > "build/${map}Geocoder.$ext"
    done
done
flags=(-std=gnu++17 -O3 -march=native -DNDEBUG -Wall -Wno-deprecated-declarations
       -DI18N_PHONENUMBERS_USE_STDMUTEX -DI18N_PHONENUMBERS_USE_ALTERNATE_FORMATS
       -DI18N_PHONENUMBERS_USE_ICU_REGEXP -DI18N_PHONENUMBERS_USE_TR1_UNORDERED_MAP
       -Igoogle/cpp/src -I. -Ibuild -I"$PH/include" -I"$SDK/include")
objs=()
pids=()
for file in Maps.cpp Probe.cpp build/PhGeocoder.cc build/NumericGeocoder.cc "$PH/src/PhString.cpp"; do
    obj="build/$(basename "$file").o"
    objs+=("$obj")
    "${CXX:-g++}" "${flags[@]}" -c "$file" -o "$obj" &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
"${CXX:-g++}" "${objs[@]}" build/libgeocoding.a build/libphonenumber.a \
    -L"$SDK/lib" -Wl,-rpath,"$SDK/lib" -lPerfectHashOnlineCore \
    $(pkg-config --libs absl_strings absl_synchronization absl_node_hash_set protobuf icu-i18n) \
    -o build/Probe
