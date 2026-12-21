/*++
Copyright (c) 2026 Trent Nelson
SPDX-License-Identifier: Apache-2.0

Module Name:
    Sentinels.cpp

Abstract:
    Replace display text with a unique pointer per key, then replay
    every lookup outside the timing program to check exact identity.
--*/
#include "Maps.hpp"
#include <phonenumbers/geocoding/area_code_map.h>
#include <phonenumbers/phonenumber.pb.h>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <numeric>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

int main()
{
    using namespace i18n::phonenumbers;
    const auto Util = PhoneNumberUtil::GetInstance();
    const PrefixDescriptions *Data = nullptr;
    for (int I = 0; I < get_prefix_language_code_pairs_size(); ++I) {
        if (std::string(get_prefix_language_code_pairs()[I]) == "1_en") {
            Data = get_prefix_descriptions(I);
        }
    }
    if (!Data || Data->prefixes_size != 32498) {
        throw std::runtime_error("unexpected table");
    }
    const size_t Count = Data->prefixes_size;
    std::vector<std::string> Keys(Count);
    std::vector<const char *> Labels(Count);
    for (size_t I = 0; I < Count; ++I) {
        Keys[I] = std::to_string(Data->prefixes[I]);
        Labels[I] = Keys[I].c_str();
    }
    if (std::set<const char *>(Labels.begin(), Labels.end()).size() != Count) {
        throw std::runtime_error("duplicate pointer");
    }
    std::vector<size_t> FromFixture(Count);
    std::iota(FromFixture.begin(), FromFixture.end(), size_t(0));
    std::sort(FromFixture.begin(), FromFixture.end(), [&](size_t L, size_t R) {
        return Keys[L] < Keys[R];
    });

    PrefixDescriptions Tagged = *Data;
    Tagged.descriptions = Labels.data();
    AreaCodeMap Stock, Control;
    PhMap Indexed;
    NumericMap Numeric;
    Stock.ReadAreaCodeMap(&Tagged);
    Control.ReadAreaCodeMap(&Tagged);
    Indexed.ReadAreaCodeMap(&Tagged);
    Numeric.ReadAreaCodeMap(&Tagged);
    std::cout << "dataset,unique_tags,queries,hits,misses,distinct_hit_keys\n";
    for (const std::string Order : {"sorted", "shuffle"}) {
        std::ifstream Input("nanp-" + Order + ".tsv");
        std::string Digits;
        uint32_t Id;
        size_t Hits = 0, Misses = 0;
        std::set<const char *> Seen;
        while (Input >> Id >> Digits) {
            PhoneNumber Number;
            if (Util->Parse("+" + Digits + "0000", "ZZ", &Number) !=
                PhoneNumberUtil::NO_PARSING_ERROR) {
                throw std::runtime_error("parse failure");
            }
            const char *Expected = nullptr;
            if (Id == UINT32_MAX) {
                ++Misses;
            } else {
                Expected = Labels[FromFixture.at(Id)];
                Seen.insert(Expected);
                ++Hits;
            }
            if (Stock.Lookup(Number) != Expected ||
                Control.Lookup(Number) != Expected ||
                Indexed.Lookup(Number) != Expected ||
                Numeric.Lookup(Number) != Expected) {
                throw std::runtime_error("prefix identity mismatch");
            }
        }
        if (!Input.eof() || Hits != 196657 || Misses != 1354) {
            throw std::runtime_error("fixture mismatch");
        }
        std::cout << Order << ',' << Count << ',' << Hits + Misses << ','
                  << Hits << ',' << Misses << ',' << Seen.size() << '\n';
    }
}
