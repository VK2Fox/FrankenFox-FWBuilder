# DM32 POCSAG RX bench build

Experimental branch only. Use a test radio and an authorised synthetic source. Back up your codeplug and keep a known working firmware available. This adds receive processing only. The radio's normal transmit controls remain active.

Select an FM channel with APRS receive audio capture active. Open Tools → POCSAG RX. Select Baud to cycle through 1200, 512 and 2400 and Format for Alpha or Numeric. Either change clears the current session. Both polarities are checked automatically.

No FM audio means no recent samples. Seeking sync means the stream has not locked. The latest page shows its RIC, function and up to 96 printable characters in six rows. Incomplete indicates a detected error or interruption. Truncated indicates the buffer filled. Leaving clears the page. There is no persistent log.

This uses the existing 8 kHz FM receive path. Audio filtering, squelch and capture availability need physical testing. Do not rely on this for operational alerts.

Select Self-test near the bottom of the list to pause reception and decode generated audio internally. Scroll up to check Test passed, RIC 98760, function 3 and TEST VK2FOX in Alpha or 12345 in Numeric. Select Resume RX to clear the test and listen again. This checks decoding and the display independently of RF capture.
