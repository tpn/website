# A C++ prefix map inside libphonenumber

This directory reproduces three measurements for the English +1 geocoder.
It contains benchmark code, an exchange-membership snapshot and timing
data. The build downloads the upstream libraries at pinned commits.

## Read the results

Run these two checks with Python 3.10 or later from this directory,
without optimization.

```sh
python3 verify.py
python3 verify.py sensitivity map
```

- `results.csv` includes each measured pass and both warmups. The `ns`
  column is elapsed wall time for the entire pass. Divide by `count`.
- `summary.csv` gives per-query medians and ranges for passes 0 through 6.
  The last column divides the median for stock by the median for that row.
- `setup.csv` records one direct map initialization per method and process,
  in nanoseconds, plus the PhPrefix index's estimated resident bytes.
- `counts.csv` separates the result of a direct prefix query from the
  decision made by the full geocoder, using the unmodified library.
- `sentinels.csv` reports an untimed check of exact prefix identity.
- `sensitivity/` contains a second set of map-only measurements. Keep
  these separate from the main benchmark. They use the same executable,
  inputs and pass counts. Before this four-process batch, an idle check
  recorded 5.1% overall CPU use, 3.5% on the pinned CPU and 2.8% on its
  sibling over four seconds. The corresponding figures after the entire
  batch were 12.9%, 1.8% and 9.8%. These are snapshots on a shared host.

## Rebuild and run

The measured build used 64-bit Ubuntu 24.04, GCC 13.3, CMake 4.3.2, ICU
74.2, protobuf 3.21.12 and Abseil 20220623.1. On Ubuntu, use the development
packages for ICU, protobuf and Abseil plus `protobuf-compiler`, GNU build
tools, CMake 3.20 or newer, Ninja, NASM, Clang, LLVM tools, pkg-config,
Python 3.10 or later, curl, GNU tar, sed and taskset. Start in this
directory. Set `CPU` to a free logical CPU on your machine and keep its
sibling idle.

```sh
bash sdk.sh
export SDK="$PWD/sdk"
export PH="$PWD/ph-src/examples/string-prefix-perfecthash"
bash build.sh
python3 fixtures.py
sha256sum -c inputs.sha256
bash counts.sh
cmp counts.csv build/counts.csv
bash sentinels.sh
cmp sentinels.csv build/sentinels.csv
export CPU=19
bash run.sh timings
python3 verify.py timings
bash run.sh repeat map
python3 verify.py repeat map
```

`sources.json` records the upstream commits and SHA-256 digests of the
inputs and measured executable. The executable embeds a local SDK
runtime search path, so builds in different directories can produce
different hashes without changing the code.

The first build uses the [OnlineCore SDK](https://github.com/tpn/perfecthash/tree/bd1e52d1237eb69709997641b830953a6a067a8d)
from the original benchmark and the [PhString example](https://github.com/tpn/perfecthash/tree/ca03b8ccd5edf35497c3cecf240fe3545202e1de/examples/string-prefix-perfecthash)
at the published revision. The SDK release build uses the
`online-rawdog-jit` profile. The source archive lacks Git tags, so the
rebuild supplies the original 0.74.0 project version explicitly.
The probe requires a solved CHM graph and runs on the CPU.

The second build compiles [Google's C++ library](https://github.com/google/libphonenumber/tree/48eba20d8b96f304d59d0a0f268949cb68b1103f/cpp)
from source with the ICU regular expression engine, C++ standard mutexes,
upstream phone metadata and the upstream C++ geocoding data generator.
The libraries, adapters, benchmark and PhString example use GCC release
flags, `-O3 -DNDEBUG -march=native`, C++17 and no link-time optimization.
The prebuilt OnlineCore SDK uses its own release defaults.

## Inputs

The [NANPA assignment report](https://nanpa.com/reports/co-code-reports/cocodes_assign)
is a rotating download. The December 21, 2026 snapshot yielded 198,011
distinct in-service US exchanges with `Use=AS` and `In Service=Yes`.
The SHA-256 of the source ZIP was
`12578f3378c5cde277950fc79513b1d413f1dc8e956fc33fb6af2523d86f5826`.
The included `exchanges.bin.gz` stores precisely one membership bit for
each six-digit NPA-NXX code. In the uncompressed file, code `n` is bit
`n % 8` of byte `n // 8`, with bit 0 least significant. If you have
that day's ZIP you can check the snapshot against the source.

```sh
python3 fixtures.py CoCodeAssignment_Utilized_AllStates_Public.zip
```

Each exchange gets equal weight. No subscriber records or call traffic
are used. The program prepends +1 and appends four synthetic zero digits
to each exchange before calling Google's parser. The longest key in
[the table](https://github.com/google/libphonenumber/blob/48eba20d8b96f304d59d0a0f268949cb68b1103f/resources/geocoding/en/1.txt)
is seven digits including country code 1. The synthetic suffix cannot
affect a direct map match. Number classification by the full library can
depend on all digits. No calls are placed, and these constructed inputs
are not a list of numbers to contact.

`fixtures.py` emits sorted and shuffled queries. The shuffle uses Python
`random.Random(20261221)`. Each TSV row contains the longest matching
key's position in lexicographic order, or 4294967295 for a miss, then a
tab and seven digits. The C++ harness reconstructs these positions from
the generated metadata, which uses numeric order. It verifies every row
against a separate prefix walk and checks every returned pointer against
its expected generated string or null. Identical display strings can
share pointers, so a separate untimed replay also replaces the array of
display strings with distinct pointers to the 32,498 prefix texts.
Every map then has to return exactly the expected pointer or null on both
input streams. The 196,657 hits span 29,673 distinct keys.

For geocoding, the unmodified
library supplies the full expected vector of strings.

## What is timed

1. `map` starts from an already parsed PhoneNumber. Stock calls
   [AreaCodeMap::Lookup](https://github.com/google/libphonenumber/blob/48eba20d8b96f304d59d0a0f268949cb68b1103f/cpp/src/phonenumbers/geocoding/area_code_map.cc#L42-L74)
   on Google's generated English +1 table. The PhPrefix variant uses
   Google's national-number and country-code formatting, calls
   `Longest` on the concatenated digits and fetches the same description
   pointer by index. The integer control assumes this exact +1 format.
   It reads the parsed national number, divides by 10,000, adds
   1,000,000, then tries the four possible lengths with
   `std::lower_bound` on the original sorted integer array. This
   specialization requires the validated format and table used here.
2. `geo` calls [GetDescriptionForNumber](https://github.com/google/libphonenumber/blob/48eba20d8b96f304d59d0a0f268949cb68b1103f/cpp/src/phonenumbers/geocoding/phonenumber_offline_geocoder.cc#L165-L176)
   with the English locale on the same parsed inputs. It performs
   number classification, geographic checks and fallback as applicable.
   The stock and duplicate controls use upstream code. The two adapters
   use separately compiled copies of the same geocoder with a renamed
   class, include guard and map type, plus adjusted includes. Inspect
   `build.sh` for every substitution. No change is made to the parser,
   fallback logic, mutex, data or number-type checks.
3. `parse` also runs PhoneNumberUtil::Parse on each preconstructed
   international string with region ZZ inside the timer, producing a
   new PhoneNumber before calling the geocoder.

The full results include writing the output pointer or string to a
preallocated vector. A steady clock brackets the entire loop. Each
pass verifies all answers after the timer stops. Parsing the fixture,
initializing the map, constructing reference answers and warming lazy
caches are outside the reported medians.

The main run used one pinned thread on an AMD Ryzen Threadripper PRO
7975WX. The recorded run used a local lock to serialize cooperating
benchmarks and checked for less than 25% CPU use on the host, the
selected CPU and its sibling over four seconds before each process.
The portable runner sets affinity and leaves machine scheduling to you.
Each stage and dataset starts a new process for each order.
The forward order visits stock, PhPrefix, specialized integer and a
second independent instance of stock. The reverse order reverses those
four visits and the order of the two datasets. The second stock instance
provides the A/A control in `control` rows. Passes -2 and -1 warm up
each path. The next seven passes count toward the median. The machine
was shared, so compare the two stock observations and the two orders
before interpreting small differences.

Map setup times cover `ReadAreaCodeMap` on fresh adapter objects after
loading the corpus. The stock map references static generated arrays.
The PhPrefix setup also formats keys and builds its index. The estimate
from `ResidentBytes()` excludes the shared generated metadata, peak
construction memory and process overhead. Each adapter uses the same
description strings. Sub-microsecond setup measurements include clock
overhead and are only useful as an indication of scale.


## Source and data

The benchmark programs and scripts are copyright 2026 Trent Nelson
and distributed under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0).
The exchange membership data are derived from the NANPA report linked
above. The build retrieves Google libphonenumber and PerfectHash under
their respective upstream licenses.
