# Dactyl Pico (handwired, un seul Raspberry Pi Pico)

- Rangées R0-R5 : GP16-GP21 (R5 = pouces)
- Colonnes droite C0-C5 : GP0-GP5 ; gauche C6-C11 : GP11 → GP6 (GP11 = bord extérieur, GP6 = centre)
- Diodes COL2ROW

    make handwired/dactyl_pico:vial      # avec Vial (remappage sans reflasher)
    make handwired/dactyl_pico:default

Bootloader : double appui sur RESET, ou maintenir Échap (gauche) en branchant,
ou Fn + Échap (QK_BOOT).
