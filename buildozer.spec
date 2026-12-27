[app]

title = 90 Days to Transform Yourself
package.name = ninetydaytransform
package.domain = org.transformyourself
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf,txt
version = 1.0.0
requirements = python3,kivy
orientation = portrait
fullscreen = 0

# Android build settings
android.api = 35
android.minapi = 23
android.archs = arm64-v8a
android.allow_backup = True
android.private_storage = True

# App permissions: no internet permission is needed for this offline-first version.
# Add permissions only when a feature genuinely requires them.

[buildozer]
log_level = 2
warn_on_root = 1
