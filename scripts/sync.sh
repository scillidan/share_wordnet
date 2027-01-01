#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
DOWNLOAD="$ROOT/download"
mkdir -p "$DOWNLOAD"
cd "$ROOT"

if (($#)); then
	echo "unknown argument: $1 (sync does not accept a version)" >&2
	exit 2
fi

version=3.1
[[ "$version" =~ ^[0-9]+\.[0-9]+$ ]] || {
	echo "invalid WordNet version: $version" >&2
	exit 1
}
archive="$DOWNLOAD/wn$version.dict.tar.gz"
source="$DOWNLOAD/wn$version-dict"
url="https://wordnetcode.princeton.edu/wn$version.dict.tar.gz"
archive_tmp="$DOWNLOAD/.wn$version.dict.tar.gz.tmp.$$"
source_tmp="$DOWNLOAD/.wn$version-dict.tmp.$$"
api_tmp="$DOWNLOAD/.releases-latest.$$.json"
version_tmp="$DOWNLOAD/.version.tmp.$$"
release_tmp="$DOWNLOAD/.new-release.tmp.$$"
trap 'rm -f "$archive_tmp" "$api_tmp" "$version_tmp" "$release_tmp"; rm -rf "$source_tmp"' EXIT

check_source_version() {
	local directory=$1 name file
	for name in data.adj data.adv data.noun data.verb index.adj index.adv index.noun index.verb; do
		file="$directory/$name"
		[[ -f "$file" ]] || {
			echo "WordNet source is missing $name" >&2
			return 1
		}
		if ! grep -F -m 1 "WordNet $version Copyright" "$file" >/dev/null; then
			echo "WordNet version marker 'WordNet $version Copyright' not found in $name header" >&2
			return 1
		fi
	done
}

curl -fsSL --retry 3 --head "$url" -o /dev/null
if [[ -d "$source" ]] && check_source_version "$source"; then
	echo "already downloaded and verified: ${source#"$ROOT/"}" >&2
else
	if [[ -s "$archive" ]]; then
		cp "$archive" "$archive_tmp"
	else
		curl -fL --retry 3 "$url" -o "$archive_tmp"
	fi
	mkdir -p "$source_tmp"
	tar --force-local -xzf "$archive_tmp" -C "$source_tmp" --strip-components=1
	check_source_version "$source_tmp"
	mv -f "$archive_tmp" "$archive"
	rm -rf "$source"
	mv "$source_tmp" "$source"
fi
printf '%s\n' "$version" >"$version_tmp"
mv -f "$version_tmp" "$DOWNLOAD/.version"

repo=${GITHUB_REPOSITORY:-}
if [[ -z "$repo" ]]; then
	remote=$(git -C "$ROOT" remote get-url origin)
	repo=$(printf '%s\n' "$remote" | sed -E 's#.*github\.com[:/]##; s#\.git$##')
fi
api=(curl -sS -L --retry 3 -H 'Accept: application/vnd.github+json')
if [[ -n "${GH_TOKEN:-}" ]]; then
	api+=(-H "Authorization: Bearer $GH_TOKEN")
fi
if ! http_code=$("${api[@]}" -o "$api_tmp" -w '%{http_code}' "https://api.github.com/repos/$repo/releases/latest"); then
	echo "GitHub Release query failed (network/timeout error)" >&2
	exit 1
fi

new_release=true
if [[ "$http_code" == "404" ]]; then
	echo "No GitHub Release exists yet; a first release is allowed." >&2
elif [[ "$http_code" == "200" ]]; then
	latest=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["tag_name"].removeprefix("v"))' "$api_tmp" 2>/dev/null || true)
	[[ "$latest" =~ ^[0-9]+\.[0-9]+$ ]] || {
		echo "invalid latest Release tag in GitHub response (HTTP $http_code)" >&2
		exit 1
	}
	new_release=false
	if [[ "$version" != "$latest" && "$version" == "$(printf '%s\n' "$latest" "$version" | sort -V | tail -n 1)" ]]; then
		new_release=true
	fi
	echo "Upstream $version compared with latest GitHub Release $latest: higher=$new_release" >&2
else
	echo "GitHub Release query failed with HTTP $http_code" >&2
	exit 1
fi

printf '%s\n' "$new_release" >"$release_tmp"
mv -f "$release_tmp" "$DOWNLOAD/.new-release"
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
	{
		printf 'version=%s\n' "$version"
		printf 'new_release=%s\n' "$new_release"
	} >>"$GITHUB_OUTPUT"
fi
printf '%s\n' "$version"
