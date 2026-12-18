$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class NativeEmf {
    [StructLayout(LayoutKind.Sequential)]
    public struct Rect { public int Left, Top, Right, Bottom; }
    [DllImport("gdi32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    public static extern IntPtr GetEnhMetaFile(string path);
    [DllImport("gdi32.dll", SetLastError=true)]
    public static extern bool PlayEnhMetaFile(IntPtr hdc, IntPtr emf, ref Rect rect);
    [DllImport("gdi32.dll")]
    public static extern bool DeleteEnhMetaFile(IntPtr emf);
}
'@
$stage = Join-Path $PSScriptRoot 'verified_wireshark_v2'
foreach ($file in Get-ChildItem -LiteralPath $stage -Filter 'native-page-*.emf') {
    $img = [Drawing.Image]::FromFile($file.FullName)
    $width = 1520
    $height = [int][Math]::Round($width * $img.Height / $img.Width)
    $bmp = New-Object Drawing.Bitmap $width,$height
    $canvas = [Drawing.Graphics]::FromImage($bmp)
    $handle = [NativeEmf]::GetEnhMetaFile($file.FullName)
    $area = [NativeEmf+Rect]::new()
    $area.Right = $width
    $area.Bottom = $height
    try {
        $canvas.Clear([Drawing.Color]::White)
        $dc = $canvas.GetHdc()
        try {
            if (-not [NativeEmf]::PlayEnhMetaFile($dc, $handle, [ref]$area)) {
                throw "Unable to render $($file.Name)"
            }
        } finally { $canvas.ReleaseHdc($dc) }
        $bmp.Save((Join-Path $stage ($file.BaseName + '-gdi.png')), [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        [void][NativeEmf]::DeleteEnhMetaFile($handle)
        $canvas.Dispose()
        $bmp.Dispose()
        $img.Dispose()
    }
}
