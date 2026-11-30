# Feedback loop: offline station <-> development (Mac + chat)

```
 development (Mac, this repo, chat)                       station (offline Windows, C:\SBS)
 ---------------------------------                        ---------------------------------
 validate / calibrate / fix  --git push-->  GitHub
                                              |  internet PC: git pull (+ fetch_offline_bundle.bat
                                              |  only when station/bundle_release.txt changed)
                                              v
                                          USB / disc  ------------------------>  copy repo folder,
                                                                                 install_station.bat (first time)
                                                                                 run_selftest.bat
                                                                                 run_station_validation.bat 8   (once per code version)
                                                                                 run_dataset.bat SEED COUNT WORKERS
                                                                                 make_feedback.bat
 read FEEDBACK.md, decide  <-- chat paste / attach zip  <--  USB  <------------  feedback\FEEDBACK_<host>_<time>.zip
```

What to send back after each station session:
1. **Quick**: paste the `SBS FEEDBACK` block that `make_feedback.bat` prints into the chat
   (or a phone photo of it).
2. **Full**: attach `feedback\FEEDBACK_<host>_<time>.zip` to the chat (it is small: no raw
   dataset, only statistics, failures/outliers with log tails, self-test and validation).
3. Optional: commit the zip into this folder from the internet PC so the history is kept.

Rules that keep the training data clean:
* one run folder (seed) = one code version + one calibration (`D211` if mixed);
* after any update from development, start a NEW seed: `run_dataset.bat <new seed> ...`;
* never delete failed records: they are part of the feedback.
