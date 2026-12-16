#!/usr/bin/env bash

for dir in frames-*; do
  [[ -d "$dir" ]] || continue
  suffix=${dir#frames-}
  [[ -n "$suffix" ]] || continue

  ./make-video.sh "$suffix" || {
    status=$?
    if [[ $status -eq 1 ]]; then
      echo "Skipping failure for $dir; continuing."
      continue
    fi
    exit "$status"
  }
done
