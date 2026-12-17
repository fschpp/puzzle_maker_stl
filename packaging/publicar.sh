#!/usr/bin/env bash
# Sube archivos al Release de la etiqueta, creándolo si no existe. Lo usan los dos workflows:
# el que llega primero crea el Release y el otro solo agrega sus archivos.
# Uso: packaging/publicar.sh vX.Y.Z archivo...   (necesita GH_TOKEN, GITHUB_REPOSITORY y GITHUB_SHA)
set -euo pipefail
tag=$1
shift
notas=$(mktemp)
sed -e "s/{{VERSION}}/${tag#v}/g" -e "s/{{COMMIT}}/$GITHUB_SHA/g" packaging/NOTAS_RELEASE.md > "$notas"
for _ in 1 2 3 4 5 6; do
    gh release view "$tag" --repo "$GITHUB_REPOSITORY" >/dev/null 2>&1 ||
        gh release create "$tag" --repo "$GITHUB_REPOSITORY" --target "$GITHUB_SHA" \
            --title "Puzzle Maker ${tag#v}" --notes-file "$notas" || true
    gh release upload "$tag" "$@" --repo "$GITHUB_REPOSITORY" --clobber && exit 0
    sleep 10
done
exit 1
