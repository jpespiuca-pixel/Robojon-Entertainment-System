#!/bin/sh
# Exercita o LibreOffice sem deixar perfil ou arquivos na ISO.
set -eu
cd "$HOME"
printf 'Robojon\n' > teste.txt
printf 'Nome,Valor\nRobojon,1\n' > dados.csv
mkdir META-INF
printf %s application/vnd.oasis.opendocument.presentation > mimetype
cat > META-INF/manifest.xml <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">
  <manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.presentation"/>
  <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
</manifest:manifest>
XML
cat > content.xml <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
    xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" office:version="1.3">
  <office:body>
    <office:presentation><draw:page draw:name="Robojon"/></office:presentation>
  </office:body>
</office:document-content>
XML
zip -q -0 slide.odp mimetype
zip -q slide.odp META-INF/manifest.xml content.xml
libreoffice --headless --convert-to odt teste.txt
libreoffice --headless --convert-to ods dados.csv
libreoffice --headless --convert-to pptx slide.odp
libreoffice --headless --convert-to docx teste.odt
libreoffice --headless --convert-to xlsx dados.ods
libreoffice --headless --convert-to pdf teste.odt
for file in teste.odt teste.pdf teste.docx dados.ods dados.xlsx slide.pptx; do
    test -s "$file"
done
