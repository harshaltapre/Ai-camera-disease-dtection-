param(
    [string]$InputJson,
    [string]$OutDir
)

Add-Type -AssemblyName System.Drawing
$utf8 = [System.Text.Encoding]::UTF8
$data = Get-Content -Path $InputJson -Raw -Encoding UTF8 | ConvertFrom-Json

if (!(Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir | Out-Null }

$font = New-Object System.Drawing.Font("Nirmala UI", 10, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)
$sf = [System.Drawing.StringFormat]::GenericTypographic
$sf.FormatFlags = [System.Drawing.StringFormatFlags]::MeasureTrailingSpaces

$meta = @()

foreach ($prop in $data.PSObject.Properties) {
    $key = $prop.Name
    foreach ($lang in @("hi", "mr")) {
        $text = $prop.Value.$lang
        $bmpTmp = New-Object System.Drawing.Bitmap(1, 1)
        $gTmp = [System.Drawing.Graphics]::FromImage($bmpTmp)
        $gTmp.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::SingleBitPerPixelGridFit
        $sz = $gTmp.MeasureString($text, $font, 1000, $sf)
        $w = [Math]::Max(8, [int][Math]::Ceiling($sz.Width) + 2)
        $h = 16
        $gTmp.Dispose()
        $bmpTmp.Dispose()

        $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.Clear([System.Drawing.Color]::White)
        $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::SingleBitPerPixelGridFit
        $brush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::Black)
        $g.DrawString($text, $font, $brush, 1, 0, $sf)
        $brush.Dispose()
        $g.Dispose()

        $outPng = Join-Path $OutDir ("{0}_{1}.png" -f $key, $lang)
        $bmp.Save($outPng, [System.Drawing.Imaging.ImageFormat]::Png)
        $bmp.Dispose()

        $meta += [PSCustomObject]@{ key = $key; lang = $lang; w = $w; h = $h; png = $outPng }
    }
}

$meta | ConvertTo-Json | Set-Content -Path (Join-Path $OutDir "meta.json") -Encoding UTF8
Write-Host ("Rasterized " + $meta.Count + " Devanagari strips")
