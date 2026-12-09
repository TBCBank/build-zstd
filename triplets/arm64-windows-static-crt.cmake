# zstd.dll for ARM64 Windows that does not need the VC++ redistributable:
# a DLL (dynamic library linkage) built against the static CRT (/MT), release only.
set(VCPKG_TARGET_ARCHITECTURE arm64)
set(VCPKG_CRT_LINKAGE static)
set(VCPKG_LIBRARY_LINKAGE dynamic)
set(VCPKG_BUILD_TYPE release)
