/*++
Copyright (c) 2026 Trent Nelson
SPDX-License-Identifier: Apache-2.0

Module Name:
    Counts.cpp

Abstract:
    Untimed classification of the inputs seen by the stock geocoder.
--*/
#include <phonenumbers/phonenumber.pb.h>
#include <phonenumbers/phonenumberutil.h>
#include <phonenumbers/geocoding/phonenumber_offline_geocoder.h>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>

int main()
{
    using namespace i18n::phonenumbers;
    const auto Util = PhoneNumberUtil::GetInstance();
    PhoneNumberOfflineGeocoder Geo;
    std::ifstream In("nanp-sorted.tsv");
    std::map<std::string, int> Counts;
    uint32_t Id;
    std::string Exchange;
    int N = 0;
    while (In >> Id >> Exchange) {
        PhoneNumber Number;
        if (Util->Parse("+" + Exchange + "0000", "ZZ", &Number) !=
            PhoneNumberUtil::NO_PARSING_ERROR) {
            throw std::runtime_error("parse failure");
        }
        const auto Type = Util->GetNumberType(Number);
        std::string Group;
        if (Type == PhoneNumberUtil::UNKNOWN) {
            Group = "unknown";
        } else if (!Util->IsNumberGeographical(Type, Number.country_code())) {
            Group = "nongeographic";
        } else {
            Group = "geographic";
        }
        const auto Result = Geo.GetDescriptionForNumber(Number, Locale::getEnglish());
        Group += Id == UINT32_MAX ? ",miss" : ",hit";
        Group += Result.empty() ? ",empty" : ",nonempty";
        ++Counts[Group];
        ++N;
    }
    if (!In.eof() || N != 198011) {
        throw std::runtime_error("fixture error");
    }
    std::cout << "number_type,map_result,geocoder_result,count\n";
    for (const auto &Entry : Counts) {
        std::cout << Entry.first << ',' << Entry.second << '\n';
    }
}
