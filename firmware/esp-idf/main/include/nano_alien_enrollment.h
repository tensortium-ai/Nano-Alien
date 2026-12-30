#pragma once

#include <stddef.h>

#include "esp_err.h"
#include "nano_alien_identity.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    NANO_ALIEN_ENROLLMENT_TRANSPORT_WIFI = 0,
    NANO_ALIEN_ENROLLMENT_TRANSPORT_BLE,
    NANO_ALIEN_ENROLLMENT_TRANSPORT_ETHERNET,
    NANO_ALIEN_ENROLLMENT_TRANSPORT_USB,
} nano_alien_enrollment_transport_t;

/**
 * Submit proof-of-possession to the Overlord and return the pending node UUID.
 *
 * server_base_url must be an HTTPS origin/base path without query or fragment.
 * root_ca_pem must be a caller-provided PEM trust anchor for that server.
 * keypair must be a previously provisioned/persisted identity; this function
 * never generates or stores private keys or invitation tokens.
 *
 * The Overlord's successful response means pending administrator approval,
 * not an active/trusted node. No bearer credential is issued by enrollment.
 * Invitation tokens and request/response bodies are never logged.
 */
esp_err_t nano_alien_enrollment_submit(
    const char *server_base_url,
    const char *root_ca_pem,
    const char *invitation_token,
    const nano_alien_identity_keypair_t *keypair,
    const char *hardware_profile_id,
    nano_alien_enrollment_transport_t transport,
    const char *firmware_version,
    char *out_pending_node_id,
    size_t out_pending_node_id_size);

#ifdef __cplusplus
}
#endif
