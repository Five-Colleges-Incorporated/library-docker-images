#!/usr/bin/env bash
set -euo pipefail

pyversion="$(cat .python-version)"

if [[ ${1:-} == "--relock" ]]; then
	git checkout requirements.lock || true
	uv pip compile --python-version "$pyversion" --no-cache ./requirements.txt >requirements.lock
	git --no-pager diff requirements.lock
fi

build="$RANDOM"
echo "building $build"
docker build \
	--build-arg PYTHON_VERSION="$pyversion" \
	-t edu.fivecolleges.libraries.ldlite-circ-snapshot:latest \
	-t edu.fivecolleges.libraries.ldlite-circ-snapshot:"$build" \
	.
