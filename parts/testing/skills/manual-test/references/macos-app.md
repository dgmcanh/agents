# Driving a macOS app

A check on a native window — a hover, a click, full screen, a transition — runs against the real app with a real pointer, and reads the result off pixels and off the view tree, never off what the code says should happen. This page holds the recipe and the tools.

## The tools

Sources live in `scripts/macos/`. Compile them once per repo, from the workspace root, into the repo's git-ignored `.build/driver/`:

```bash
D=~/.handbook/parts/testing/skills/manual-test/scripts/macos
R=<the app's repo, from the workspace root>
mkdir -p $R/.build/driver
swiftc -O $D/macapp-driver.swift -o $R/.build/driver/macapp-driver
swiftc -O $D/image-tool.swift -o $R/.build/driver/image-tool
```

| Tool | Does |
| --- | --- |
| `macapp-driver <app> check` | Prints the Accessibility trust state and asks the user for the grant when it is missing. |
| `macapp-driver <app> windows` | Every window the app owns: id, size, origin. The id is what `screencapture -l` takes. |
| `macapp-driver <app> fullscreen on\|off` | The first window, through the accessibility API. The same as the green button. |
| `macapp-driver <app> hover` | The pointer to the top edge of the app's screen, held, then into the toolbar row, then away. |
| `macapp-driver <app> move x y`, `click x y`, `rightclick x y`, `dblclick x y` | A pointer move, a left click, a right click or a double click, in screen points from the top left. |
| `macapp-driver <app> place x y` | The first window's top-left corner, through the accessibility API — the way to put a window on a given display before a full screen check. |
| `macapp-driver <app> drag x1 y1 x2 y2`, `key code [shift] [cmd]`, `scroll x y lines` | A left press dragged in steps from one point to another, as on a drag region; a key press by virtual key code (Tab 48, Escape 53) to the focused app; a wheel scroll at a point, positive lines down. |
| `image-tool px <png> x,y ...` | The rgb under each pixel. A colour difference of a few units is real; the eye misses it. |
| `image-tool column <png> x y0 y1 step` | The red channel down a column, for finding a band or a shadow. |
| `image-tool crop`, `stack` | The top-left of a capture, and several captures on top of each other for a single look. |
| `image-tool frames <mov> from to step dir x,y ...` | A PNG per frame of a `screencapture -V` recording and the rgb at each point per frame. |

## The pointer needs the user's grant, once

macOS drops pointer events posted by a process without the Accessibility grant: the cursor moves, and nothing under it reacts — no hover, no click, no reveal. `CGEvent.post` from a shell, from `osascript` and from a script launched through Terminal.app all behave that way, and `AXIsProcessTrusted()` reads `false` for each. The driver binary is the process to grant.

- **Run `macapp-driver <app> check`.** macOS shows its prompt and lists the binary under System Settings > Privacy & Security > Accessibility. The user turns it on. Say so in the chat; nothing else unblocks it.
- **The grant follows the binary's path.** Compile to the same path every time, `.build/driver/macapp-driver`, and the grant survives a rebuild.
- **Never assume a run reached the app.** A test that "passed" by pointer while the grant was missing measured the resting state, and an early "success" of the untrusted driver may be the user hovering the same window. Check `trusted=true` in the driver's first output line, and run a control — a click that must change something visible — before trusting a pointer.
- **A click on a Dock app that is not active only activates it.** Its WKWebView page gets no `pointerdown` and no `click`, with a 0 or an 80 ms gap between press and release alike; an installed web-view desktop build is such an app when its window leaves `accept_first_mouse` false, the default. Click once anywhere in the window to bring the app forward, then click the target.

## Check the user is away before each pointer burst

A hand-over does not stop the user touching the machine. Read the seconds since the last keyboard or pointer input right before each burst, and again after it:

```bash
ioreg -c IOHIDSystem | awk '/HIDIdleTime/ {print int($NF/1000000000); exit}'
```

A low or falling number means the user is back: stop the pointer work and fall back to the default drive mode.

## Full screen takes the user's screen

Entering full screen puts the app over the display the pointer is on, and the pointer moves during the run. It runs only in the hand-over mode of the `manual-test` skill's drive modes; keep the run short: enter, drive, capture, exit.

## Reading the app from inside

What a pixel shows is one half; the other is what AppKit built. A debug probe in the app, behind an environment variable or a flag file, and removed before the hand-back, gives you:

- **The view tree of any window**, walked from `window.contentView?.superview` — class names via `String(describing: type(of: view))`, frames, `isHidden`, `alphaValue`, and for an `NSVisualEffectView` its `material.rawValue`. Log only on change, at 0.2s to 0.5s, so a hand-driven hover leaves a readable trail.
- **The layer tree** under `view.layer?.sublayers`, with `name`, `opacity` and `contents != nil`. AppKit names the ones that matter: `NSShadow`, `NSOpaqueBackstop`.
- **Private methods by name**, `class_copyMethodList` filtered by a regular expression, when you need to know what AppKit can be asked to do.
- **Timing off notifications**, not off delays. A dump scheduled at a fixed offset from launch ran before the transition on a cold start and reported nothing; one hooked to `NSWindow.didEnterFullScreenNotification` ran every time.

## Reading the app from outside

- **Capture a window by id**, `screencapture -x -o -l <id> out.png`. It captures whatever space the window is on, so it works while the app is full screen on another display; `-D <n>` captures the display's current space and misses it.
- **Record a transition**, `screencapture -x -V <seconds> -D <display> out.mov`, then `image-tool frames` at 0.1s. A flash of a third of a second is invisible to a screenshot and plain in the frame table.
- **Sample, do not look.** Name the pixel and the expected value: "the band at (1400,100) reads the pane's rgb(28,29,28)". A montage is for orientation; the number is the evidence.
- **Retina doubles everything.** A capture of a 2x display is in pixels; a point in the app is two of them.

## What the first run learned

- **AppKit's own dressing wins over `titlebarAppearsTransparent` in full screen.** The bar lives in `NSToolbarFullScreenWindow`, with a titlebar-material band, a shadow layer and a rule of its own.
- **The zoom into full screen is a snapshot.** Nothing set on a view during the transition reaches its frames. Animating the window's own frame through `customWindowsToEnterFullScreen(for:)` does.
- **Isolate a look in a bare window before chasing it in the app.** A forty-line AppKit window driven by the same tools answered in minutes what the app could not: the full screen band is an opaque plate over a plain view and glass over a scroll view, whatever the titlebar's transparency. Vary one thing per run and sample the same pixel.
- **A value AppKit resets needs an observer, not a setter.** The sidebar-material views had their alpha put back to 1 within a second; `observe(\.isHidden)` and `observe(\.opacity)` held them.
- **Check each kind of display.** A display with a notch reserves the menu bar's band in full screen and nothing moves on a reveal; one without slides the menu bar and the toolbar down over the content, which stays where it is. A fix measured on one is unproven on the other; `place` the window on each and run the same drive.
