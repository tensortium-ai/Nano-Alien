idf_component_register(
    SRCS "main.c" "platform.c"
    INCLUDE_DIRS "include"
    REQUIRES app_update efuse nvs_flash
)
