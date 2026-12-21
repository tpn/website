#!/usr/bin/env bash
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
sha256sum -c inputs.sha256
"${CXX:-g++}" -std=gnu++17 -O3 -march=native -DNDEBUG \
    -DI18N_PHONENUMBERS_USE_STDMUTEX -DI18N_PHONENUMBERS_USE_ALTERNATE_FORMATS \
    -DI18N_PHONENUMBERS_USE_ICU_REGEXP -DI18N_PHONENUMBERS_USE_TR1_UNORDERED_MAP \
    -Igoogle/cpp/src -I"$PH/include" -I"$SDK/include" Sentinels.cpp \
    build/Maps.cpp.o build/PhString.cpp.o build/libgeocoding.a build/libphonenumber.a \
    -L"$SDK/lib" -Wl,-rpath,"$SDK/lib" -lPerfectHashOnlineCore \
    $(pkg-config --libs absl_strings absl_synchronization absl_node_hash_set protobuf icu-i18n) \
    -o build/Sentinels
build/Sentinels > build/sentinels.csv
cat build/sentinels.csv
