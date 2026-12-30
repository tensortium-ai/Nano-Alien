idf_component_register(
    SRCS "main.c" "platform.c" "identity.c" "identity_storage.c"
    INCLUDE_DIRS "include"
    REQUIRES app_update bootloader_support efuse esp_app_format esp_partition esp_system nvs_flash libsodium
)
