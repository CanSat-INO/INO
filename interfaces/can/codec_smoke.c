#include "ino_can_draft.h"
#include <assert.h>
#include <stdint.h>
#include <string.h>
int main(void) {
    const uint8_t expected[8] = {0x3c, 0x80, 0xfd, 0x01, 0x78, 0x56, 0x34, 0x12};
    uint8_t data[8] = {0};
    struct ino_can_draft_drive_command_t input = {0, 0, 0, 0}, output = {0, 0, 0, 0};
    input.linear_velocity = 60; input.angular_velocity = -40;
    input.sequence = 1; input.lease_token = 0x12345678;
    assert(ino_can_draft_drive_command_pack(data, &input, sizeof data) == 8);
    assert(memcmp(data, expected, 8) == 0);
    assert(ino_can_draft_drive_command_unpack(&output, expected, sizeof expected) == 0);
    assert(output.linear_velocity == 60 && output.angular_velocity == -40);
    assert(output.sequence == 1 && output.lease_token == 0x12345678);
    assert(ino_can_draft_drive_command_unpack(&output, expected, 7) < 0);
    return 0;
}

