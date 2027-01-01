# share_wordnet

[![Release](https://github.com/scillidan/share_wordnet/actions/workflows/release.yml/badge.svg)](https://github.com/scillidan/share_wordnet/actions/workflows/release.yml)

Data from `Database Packages` on [WordNet](https://wordnet.princeton.edu/download) under [WordNet 3.0 license: (Download)](https://wordnet.princeton.edu/license-and-commercial-use).

## Usage

1. Download files from [Releases](https://github.com/scillidan/share_wordnet/releases).
2. Use them in GoldenDict (StarDict format), sdcv, dictd.
3. See preview screenshot [here](asset/).

### Local build

Build dependencies: `uv`, `just`, Bash, `curl`, `git`, `zip`, `tar` and `sha256sum`; Python packages come from `requirements.txt`, and check tools are pinned in `mise.toml`.

```sh
# Trust and install the mise-pinned check tools.
mise trust
mise install

# Run static checks and WordNet content checks.
just check

# Sync upstream and build supported formats (aard2 is skipped on Windows).
just gen

# Sync and generate only the HTML Tabfile (no ANSI or packages).
just gen --data

# Build from the last sync cache; sync runs only if download/.version is missing.
just gen --dist

# Select formats with repeatable --format options.
just gen --dist --format stardict --format sdcv

# Build the separate original WordNet StarDict conversion.
just gen --dist --format stardict-original

# Re-generate and check the HTML Tabfile from cached raw (catches tags missed by gen_tabfile.py).
V=$(cat download/.version); uv run scripts/gen_tabfile.py "download/wordnet-$V.raw.txt" "data/wordnet-$V.txt" && uv run scripts/check_tabfile.py "data/wordnet-$V.txt"

# Re-generate the ANSI Tabfile and check it plus round-trip against the HTML Tabfile (just gen --data does not check ANSI).
uv run scripts/gen_tabfile_ansi.py "data/wordnet-$V.txt" "data/wordnet-$V-ansi.txt" && uv run scripts/check_tabfile_ansi.py "data/wordnet-$V-ansi.txt" "data/wordnet-$V.txt"
```

### sdcv

```sh
sdcv -0 -1 --color --use-dict WordNet -n <word>
```

### dictd

```sh
# Arch
unzip wordnet-<version>-dictd.zip
sudo cp wordnet-<version>-dictd.{index,dict.dz} /usr/share/dictd/
sudo vim /etc/dict/dictd.conf
```

```
# Add database
database wordnet {
	data /usr/share/dictd/wordnet-*-dictd.dict.dz
	index /usr/share/dictd/wordnet-*-dictd.index
}
```

```sh
sudo systemctl restart dictd.service
```

```sh
dict --host localhost --port 2528 --database wordnet -n <word>
```
