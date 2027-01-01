#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"

bookname=WordNet
mode=all
formats=()

usage() {
	cat <<'EOF'
Usage: just gen [--data | --dist] [--format FORMAT]...
Formats: stardict-original, stardict, sdcv, dictd, yomichan, aard2 (default: all supported on this platform).
EOF
}

pyglossary() {
	if [[ "${OS:-}" == Windows_NT ]]; then
		uv venv --allow-existing "$ROOT/.venv"
		uv pip install --python "$ROOT/.venv" -r "$ROOT/requirements.txt"
		"$ROOT/.venv/Scripts/pyglossary.exe" --ui=cmd "$@"
	else
		uv run --no-project --with-requirements "$ROOT/requirements.txt" pyglossary --ui=cmd "$@"
	fi
}

zip_stardict() {
	local stem=$1 zip_name=$2
	local files=("$stem.ifo" "$stem.idx")
	local file
	for file in "${files[@]}"; do
		[[ -f "$file" ]] || {
			echo "packaging stardict: missing $file" >&2
			return 1
		}
	done
	if [[ -f "$stem.dict.dz" ]]; then
		files+=("$stem.dict.dz")
	elif [[ -f "$stem.dict" ]]; then
		files+=("$stem.dict")
	else
		echo "packaging stardict: missing $stem.dict or $stem.dict.dz" >&2
		return 1
	fi
	[[ ! -f "$stem.syn" ]] || files+=("$stem.syn")
	rm -f "$zip_name"
	zip -q -j "$zip_name" "${files[@]}"
}

zip_dictd() {
	local stem=$1 zip_name=$2
	[[ -f "$stem.index" ]] || {
		echo "packaging dictd: missing $stem.index" >&2
		return 1
	}
	[[ -f "$stem.dict.dz" ]] || {
		echo "packaging dictd: missing $stem.dict.dz" >&2
		return 1
	}
	rm -f "$zip_name"
	zip -q -j "$zip_name" "$stem.index" "$stem.dict.dz"
}

main() {
	mode=all
	formats=()

	while (($#)); do
		case "$1" in
		--data)
			[[ "$mode" == all ]] || {
				echo "choose only one of --data/--dist" >&2
				exit 2
			}
			mode=data
			shift
			;;
		--dist)
			[[ "$mode" == all ]] || {
				echo "choose only one of --data/--dist" >&2
				exit 2
			}
			mode=dist
			shift
			;;
		--format)
			(($# >= 2)) || {
				echo "--format requires a value" >&2
				exit 2
			}
			case "$2" in
			stardict-original | stardict | sdcv | dictd | yomichan | aard2) formats+=("$2") ;;
			*)
				echo "unsupported format: $2" >&2
				exit 2
				;;
			esac
			shift 2
			;;
		-h | --help)
			usage
			exit 0
			;;
		*)
			echo "unknown argument: $1" >&2
			usage >&2
			exit 2
			;;
		esac
	done

	is_windows=false
	[[ "${OS:-}" == Windows_NT ]] && is_windows=true

	has_format() {
		local requested=$1 f
		for f in "${formats[@]}"; do
			[[ "$f" == "$requested" ]] && return 0
		done
		return 1
	}

	if ((${#formats[@]} == 0)); then
		formats=(stardict-original stardict sdcv dictd yomichan)
		[[ "$is_windows" == true ]] || formats+=(aard2)
	fi
	if [[ "$is_windows" == true ]] && has_format aard2; then
		echo "aard2 is not supported on Windows (requires PyICU); omit --format aard2" >&2
		exit 2
	fi

	if [[ "$mode" != dist ]]; then
		bash scripts/sync.sh >&2
	elif [[ ! -s download/.version ]]; then
		bash scripts/sync.sh >&2
	fi
	version=$(cat download/.version)
	[[ "$version" =~ ^[0-9]+\.[0-9]+$ ]] || {
		echo "invalid cached version: $version" >&2
		exit 1
	}
	prefix="wordnet-$version"
	html="data/$prefix.txt"
	ansi="data/$prefix-ansi.txt"
	raw="download/$prefix.raw.txt"
	mkdir -p data dist

	if [[ "$mode" != dist ]]; then
		pyglossary "download/wn$version-dict" "$raw" \
			--read-format=Wordnet --write-format=Tabfile --name="$bookname" \
			2>&1 | tee "download/$prefix.wordnet-to-tabfile.log"
		uv run scripts/gen_tabfile.py "$raw" "$html"
	fi

	needs_html=false
	for format in "${formats[@]}"; do
		[[ "$format" == stardict-original ]] || needs_html=true
	done
	if [[ "$needs_html" == true ]]; then
		[[ -s "$html" ]] || {
			echo "missing $html; run just gen --data first" >&2
			exit 1
		}
		uv run scripts/check_tabfile.py "$html"
	fi

	if [[ "$mode" == data ]]; then
		exit 0
	fi

	if has_format sdcv || has_format dictd; then
		uv run scripts/gen_tabfile_ansi.py "$html" "$ansi"
		uv run scripts/check_tabfile_ansi.py "$ansi" "$html"
	fi

	tmp=$(mktemp -d "$ROOT/dist/.build.XXXXXX")
	trap 'rm -rf "$tmp"' EXIT
	artifacts=()
	if has_format stardict-original; then
		stem="$tmp/$prefix-stardict-original"
		pyglossary "download/wn$version-dict" "$stem" --read-format=Wordnet --write-format=Stardict --name="$bookname"
		uv run scripts/gen_patch.py "$stem.ifo" "$version"
		zip_stardict "$stem" "dist/$prefix-stardict-original.zip"
		artifacts+=("dist/$prefix-stardict-original.zip")
	fi
	if has_format stardict; then
		stem="$tmp/$prefix-stardict"
		pyglossary "$html" "$stem" --read-format=Tabfile --write-format=Stardict --name="$bookname"
		uv run scripts/gen_patch.py "$stem.ifo" "$version"
		zip_stardict "$stem" "dist/$prefix-stardict.zip"
		artifacts+=("dist/$prefix-stardict.zip")
	fi
	if has_format sdcv; then
		stem="$tmp/$prefix-sdcv"
		pyglossary "$ansi" "$stem" --read-format=Tabfile --write-format=Stardict --name="$bookname"
		uv run scripts/gen_patch.py "$stem.ifo" "$version"
		zip_stardict "$stem" "dist/$prefix-sdcv.zip"
		artifacts+=("dist/$prefix-sdcv.zip")
	fi
	if has_format dictd; then
		stem="$tmp/$prefix-dictd"
		pyglossary "$ansi" "$stem" --read-format=Tabfile --write-format=DictOrg --write-options=dictzip=true --name="$bookname"
		zip_dictd "$stem" "dist/$prefix-dictd.zip"
		artifacts+=("dist/$prefix-dictd.zip")
	fi
	if has_format yomichan; then
		pyglossary "$html" "dist/$prefix-yomichan.zip" --read-format=Tabfile --write-format=Yomichan --name="$bookname"
		artifacts+=("dist/$prefix-yomichan.zip")
	fi
	if has_format aard2; then
		pyglossary "$html" "dist/$prefix-aard2.slob" --read-format=Tabfile --write-format=Aard2Slob --name="$bookname"
		artifacts+=("dist/$prefix-aard2.slob")
	fi

	(
		cd dist
		names=()
		for file in "${artifacts[@]}"; do
			names+=("$(basename "$file")")
		done
		sha256sum "${names[@]}" >SHA256SUMS
	)
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
	main "$@"
fi
