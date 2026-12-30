#pragma once

#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define NANO_ALIEN_ED25519_PUBLIC_KEY_BYTES 32
#define NANO_ALIEN_ED25519_SECRET_KEY_BYTES 64
#define NANO_ALIEN_ED25519_SIGNATURE_BYTES 64
#define NANO_ALIEN_ENROLLMENT_CHALLENGE_BYTES 32
#define NANO_ALIEN_INVITATION_TOKEN_MAX_BYTES 512
#define NANO_ALIEN_PUBLIC_KEY_B64_BYTES 44
#define NANO_ALIEN_SIGNATURE_B64_BYTES 87
#define NANO_ALIEN_CHALLENGE_B64_BYTES 44

typedef struct {
    uint8_t public_key[NANO_ALIEN_ED25519_PUBLIC_KEY_BYTES];
    uint8_t secret_key[NANO_ALIEN_ED25519_SECRET_KEY_BYTES];
} nano_alien_identity_keypair_t;

/**
 * Initialize libsodium and generate a new Ed25519 keypair in caller-owned RAM.
 *
 * This function does not persist the secret key. Callers must not enroll with
 * an ephemeral keypair that will be lost on reset.
 */
esp_err_t nano_alien_identity_generate(nano_alien_identity_keypair_t *out_keypair);

/**
 * Sign the canonical Overlord enrollment message:
 *   "NANO-ALIEN-DEVICE-ENROLLMENT-V1\\0"
 *   || challenge[32]
 *   || SHA256(invitation_token_utf8)
 *
 * The invitation token itself is never copied into the signed message.
 */
esp_err_t nano_alien_identity_sign_enrollment(
    const nano_alien_identity_keypair_t *keypair,
    const uint8_t challenge[NANO_ALIEN_ENROLLMENT_CHALLENGE_BYTES],
    const char *invitation_token,
    uint8_t signature[NANO_ALIEN_ED25519_SIGNATURE_BYTES]);

/**
 * Encode the public key or detached signature as unpadded URL-safe Base64.
 * Output buffers must be NANO_ALIEN_*_B64_BYTES bytes, including the NUL.
 */
esp_err_t nano_alien_identity_encode_public_key(
    const nano_alien_identity_keypair_t *keypair,
    char output[NANO_ALIEN_PUBLIC_KEY_B64_BYTES],
    size_t output_size);

esp_err_t nano_alien_identity_encode_signature(
    const uint8_t signature[NANO_ALIEN_ED25519_SIGNATURE_BYTES],
    char output[NANO_ALIEN_SIGNATURE_B64_BYTES],
    size_t output_size);

/**
 * Decode the Overlord's 43-character unpadded URL-safe Base64 challenge.
 * Padded, non-canonical, malformed, or wrong-length values are rejected.
 */
esp_err_t nano_alien_identity_decode_challenge(
    const char *challenge_b64,
    uint8_t challenge[NANO_ALIEN_ENROLLMENT_CHALLENGE_BYTES]);

/** Erase caller-owned key material using libsodium's non-optimizable wipe. */
void nano_alien_identity_clear(nano_alien_identity_keypair_t *keypair);

#ifdef __cplusplus
}
#endif
