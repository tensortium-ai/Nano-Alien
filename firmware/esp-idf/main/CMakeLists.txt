idf_component_register(
    SRCS "main.c" "platform.c" "identity.c" "identity_storage.c" "enrollment.c"
    INCLUDE_DIRS "include"
    REQUIRES app_update bootloader_support efuse esp_app_format esp_http_client esp_partition esp_system spi_flash json nvs_flash libsodium
)
