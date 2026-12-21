/*++
Copyright (c) 2026 Trent Nelson
SPDX-License-Identifier: Apache-2.0

Module Name:
    Bridge.cpp

Abstract:
    Expose C++ queries with construction-time CHM checks to Rust.
--*/

#include <PerfectHash/PhString.hpp>
#include <memory>

using perfect_hash::PhString;

extern "C"
PhString *
MakeTable(
    _In_reads_(Count) const PH_STRING_VIEW *Words,
    _In_ size_t Count,
    _Out_ size_t *Bytes
    ) noexcept
{
    try {
        std::vector<PhString::View> Keys;
        Keys.reserve(Count);
        for (size_t Index = 0; Index < Count; ++Index) {
            Keys.emplace_back(Words[Index].Data, Words[Index].Length);
        }
        auto Table = std::make_unique<PhString>(Keys);
        if (!Table->UsesChm()) {
            return nullptr;
        }
        *Bytes = Table->ResidentBytes();
        return Table.release();
    } catch (...) {
        return nullptr;
    }
}

extern "C"
void
FreeTable(
    _In_ PhString *Table
    ) noexcept
{
    delete Table;
}

extern "C"
uint32_t
Exact(
    _In_ const PhString *Table,
    _In_ PH_STRING_VIEW Word
    ) noexcept
{
    return Table->Find({Word.Data, Word.Length});
}

extern "C"
uint32_t
Longest(
    _In_ const PhString *Table,
    _In_ PH_STRING_VIEW Word
    ) noexcept
{
    return Table->Longest({Word.Data, Word.Length});
}
