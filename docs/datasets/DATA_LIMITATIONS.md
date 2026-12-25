# Limits of the ManySig data

1. **Six transmitters.** This is a small set. Results may not hold for larger networks.
2. **Fixed positions.** Transmitters did not move during the captures. Received power
   alone gives 63.0% accuracy on the same receiver, against 16.7% by chance
   ([evidence](/results/track_b_wisig/public_copy_audit.json)). A high accuracy can
   therefore come partly from where a device stands, not from its hardware.
3. **Rows are not synchronised.** Row 5 at one receiver and row 5 at another are not
   known to be the same packet.
4. **Four days in one month.** Slow ageing over months or years cannot be studied.
5. **No attack recordings.** Any attack on this data is made in software.
6. **Short records.** Each packet has 256 samples, about 10 microseconds, from its start.
7. **Licence.** WiSig is shared under CC BY-NC-SA 4.0: free for non-commercial use with credit.
