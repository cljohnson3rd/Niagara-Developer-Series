# Coffee Pot Driver

Episode 1 of the driver series: a network, a device, and a ping.

This folder is source for you to read and copy. It is not a module project. Create the module yourself with Workbench's New Module tool, the same way you created the module for the earlier episodes. Then build and install it with the tooling that wizard set up.

The field bus is a small Python program in `simulator/`. It pretends to be three coffee pots. You do not need hardware. The station pings it over HTTP and shows **ok**, **down**, or **fault**.

This is teaching code. It is meant to be read out loud. It is not a production driver.

## What you need

- Niagara 4.15 Workbench, including a JENEsys or Lynxspring build.
- A station you can start.
- Python 3.7 or newer on the PATH. The simulator uses the standard library only. There is nothing to `pip install`.

Check Python from a command prompt:

```bat
python --version
```

If that fails, try `py -3 --version`. If both fail, install Python 3 from [python.org](https://www.python.org/downloads/) and check **Add python.exe to PATH**.

## 1. Start the simulator

Leave this running the whole time you are in Workbench.

Double-click:

```text
simulator\start-simulator.bat
```

Or from a command prompt in the `simulator` folder:

```bat
python coffee_pot_simulator.py
```

You should see:

```text
Coffee pot simulator
  Page:   http://localhost:8787
  Health: http://localhost:8787/health
  Pots:   http://localhost:8787/pots
```

Open [http://localhost:8787](http://localhost:8787) in a browser. Three pots (break room, engineering, trainer's desk) refresh every two seconds. Temperatures and levels move on their own. That page is what the driver is talking to.

The simulator listens on **127.0.0.1 port 8787**. Those are also the device defaults, so a new device pings the right place without edits.

Endpoint list, brew and warmer requests, and the HTTP 418 teapot switch are in [simulator/README.md](simulator/README.md).

## 2. Create your module

In Workbench, create a module with the New Module tool.

- Module name: `coffeePotDriver`
- Preferred symbol: `cpd`

`module.palette` uses those two names. If you pick different ones, change the palette line `cpd=coffeePotDriver` to match the module you actually created.

When the tool asks for dependencies, add **driver**. That is the module that contains `javax.baja.driver.BDevice`, `BDeviceNetwork`, and `BDeviceFolder`. Leave **baja** and **nre** selected. nre is where `@NiagaraType` and `Sys` come from. baja is where slots and `BComponent` come from.

You do not need the ndriver module for episode 1. These classes talk HTTP with the JDK. They do not use the ndriver message stack.

## 3. Put the files in your module

The wizard made a folder that already contains `module-include.xml`. That folder is the runtime part of your module. Copy into it like this:

| File in this repo | Where it goes in your module |
| --- | --- |
| `BCoffeePotNetwork.java` | Source folder, package `com.devseries.coffeePotDriver` |
| `BCoffeePotDevice.java` | Same package folder |
| `CoffeePotClient.java` | Same package folder. It is plain Java, not a component. |
| `module.lexicon` | Merge the keys into the lexicon the wizard already created. Do not delete its header. |
| `module.palette` | Merge the CoffeePot folder into the wizard's palette, or use this file if that palette is still empty. |
| `module-permissions.xml` | Merge the permission into the wizard's file. See the next section. Do not replace a file that already has other permissions. |

The Java package is `com.devseries.coffeePotDriver`, so the three `.java` files sit in a folder `com/devseries/coffeePotDriver` under the wizard's source directory. The package line at the top of each file has to match that folder. Slot-o-Matic fills in the generated region when you build. The copies here already contain a teaching version of that region so you can read `getHost()` and `doPing()` without building first.

`CoffeePotClient` has no `@NiagaraType`. Do not add it to `module-include.xml` or the palette.

## 4. Module permissions

Niagara 4 runs modules under a security manager. Opening a socket is not allowed unless the module asks for it.

Tridium's Niagara 4 Hardening Guide (January 2025) says that since Niagara 4.2 a module can request extra permissions, including opening sockets, and that you should read those requests before you trust a module. Tridium's Niagara 4 security talk shows what `HttpURLConnection` does when the permission was never requested:

```text
java.security.AccessControlException: access denied ("java.net.SocketPermission" "host:port" "connect,resolve")
```

The permission group for that is **NETWORK_COMMUNICATION**. The same talk lists it, and describes it as communicating with websites. The hardening guide's spy example shows a module requesting `network_communication`.

`CoffeePotClient` calls `HttpURLConnection` directly, in your module, on the station's ping thread. That is the call the security manager checks. The talk also shows that a `doPrivileged` block would move the check onto another module. This episode does not use one, so the permission has to be on **your** module.

Workbench and the station keep separate permission lists (hardening guide). Ping runs in the station, so the station request is the one that matters.

### What to put in your module

`module-permissions.xml` in this folder is a reference for the station request. The wizard may already have created that file next to `module-include.xml` (Niagara Forum 2023's NDriver session treats `module-permissions.xml` as part of the module the wizard keeps). Paste the `<req-permission>` block into the existing station group. If you have no permissions file yet, the reference file is a starting point.

```xml
<permissions>
  <niagara-permission-groups type="station">
    <req-permission>
      <name>NETWORK_COMMUNICATION</name>
      <purposeKey>Ping the coffee pot simulator over HTTP.</purposeKey>
      <parameters>
        <parameter name="hosts" value="*"/>
        <parameter name="ports" value="*"/>
        <parameter name="type" value="all"/>
      </parameters>
    </req-permission>
  </niagara-permission-groups>
</permissions>
```

`hosts` and `ports` of `*` let you point a device at localhost:8787 or at another PC later without editing the permission again. A tighter request, host `localhost` and port `8787`, matches the simulator default if you want the module to reach only that one place.

**Verified from Tridium's Niagara 4 material**

- Permission name: `NETWORK_COMMUNICATION`.
- Failure when it is missing: `AccessControlException` for `java.net.SocketPermission` with actions `connect,resolve`, from `HttpURLConnection`.
- Where to check after install: station spy page, **SecurityInfo > Policy information** (Hardening Guide). You should see this module requesting network communication, and the purpose should say why. The guide says to check Workbench and the station separately.

**Not verified from a 4.15 doc page**

The XML element names (`niagara-permission-groups`, `req-permission`, and the parameter names `hosts`, `ports`, and `type`) are the shape used by published Niagara 4 `module-permissions.xml` files, including driver samples. They agree with each other. They were not copied from a 4.15 bajadoc page opened for this write-up.

Before you rely on them, open Workbench Help and search for **requesting**. Niagara's 4.3 upgrade notes point at that Help topic for the file format. If Help shows different elements, follow Help and keep the permission name `NETWORK_COMMUNICATION`.

This driver also writes a log line with `java.util.logging.Logger` when a ping fails. **LOGGING** is a separate permission group in the security talk. It is not requested here. Whether this `Logger` call needs it was not verified. The ping does not depend on that log line.

### If the permission is missing

The client catches the security exception. `doPing` calls `pingFail`, so the device stays **{down}**. It does not go to fault. Fault Cause includes `access denied` and `SocketPermission`, plus a reminder to add `NETWORK_COMMUNICATION`.

The simulator can be healthy the whole time. The station refused to open the socket. A browser on the same PC still loads `http://localhost:8787`, because the browser is not running inside the station.

The security talk also records the denial at FINE on the logger `security.niagaraPolicy`. You do not have to turn that logger up. Fault Cause is enough.

Add the permission, rebuild, install the new jar, and restart the station.

## 5. Build and install

Build the module with the tooling your New Module wizard set up. That is the same build you use for your other module. This repo does not ship a Gradle build, on purpose.

When the build succeeds you get a jar named `coffeePotDriver-rt.jar` (module name plus the runtime profile). Put it in the Niagara **user** `modules` folder Workbench already uses for your other custom module, if the build did not copy it there itself. Do not rename the jar.

Restart Workbench. A running station does not pick up a new jar until the station is restarted too. Then start the station. Ping runs only while the station is running.

## 6. Add the network and the devices

1. Confirm the simulator window is still open and [http://localhost:8787](http://localhost:8787) loads.
2. In Workbench, open the palette **coffeePotDriver**.
3. In the station nav tree, expand **Config > Drivers**.
4. Drag **CoffeePotNetwork** onto **Drivers**.
5. Drag **CoffeePotDevice** onto that CoffeePotNetwork. Do not drop the device on the station root or on a different network. The framework faults a device that is under the wrong parent.
6. You can also double-click the network and use **New** in the Device Manager. New creates a `CoffeePotDevice` because the network class returns that type.

Select the device. On the property sheet, leave the defaults:

| Property | Value |
| --- | --- |
| Host | `localhost` |
| Port | `8787` |
| Pot Id | `breakRoom` |
| Enabled | `true` |

Pot id is how one simulator serves three devices. The ids are `breakRoom`, `engineering`, and `trainersDesk`. Spelling and capitalization have to match.

Drag two more devices onto the same network. Set their pot ids to `engineering` and `trainersDesk`. Leave host and port alone.

## 7. Check ping

Select a device and watch **Status**.

- Simulator running, pot id spelled correctly, permission in place: status becomes **{ok}** within one ping cycle. **Fault Cause** is empty.
- The wait is the network's **Ping Monitor** rate. Open that component on the network if you want to see how often it pings. You do not have to change it.
- Stop the simulator (Ctrl+C, or close its window). Within a ping cycle the devices go **{down}**. Fault Cause says it could not connect.
- Start the simulator again. Status goes back to **{ok}**.

Episode 1 does not create points. The browser page shows the live JSON. Reading those numbers into proxy points is episode 2.

### Optional: show a fault on camera

Stop the simulator and start it again with one pot marked as a teapot:

```bat
start-simulator.bat --teapot-pot trainersDesk
```

Or:

```bat
python coffee_pot_simulator.py --teapot-pot trainersDesk
```

`trainersDesk` answers **HTTP 418 I'm a teapot** (RFC 2324). That device goes **{fault}**, and Fault Cause mentions 418. The other two devices stay **{ok}**, because `/health` is still up and their own pot URLs still return 200. A fault means "it answered, and the answer is no." A down means "it did not answer."

## Files in this folder

```text
coffeePotDriver/
  README.md                    this walkthrough
  BCoffeePotNetwork.java       the network
  BCoffeePotDevice.java        host, port, pot id, and doPing()
  CoffeePotClient.java         one HTTP GET; not a component
  module.lexicon               property-sheet labels to merge
  module.palette               palette snippet (module name coffeePotDriver, symbol cpd)
  module-permissions.xml       NETWORK_COMMUNICATION request to merge
  simulator/
    coffee_pot_simulator.py    the fake pots
    start-simulator.bat        double-click launcher
    README.md                  HTTP endpoints
```

Read `BCoffeePotDevice.doPing()` first. It is the whole episode: check the properties, GET `/health`, GET `/pots/{potId}`, then call `pingOk`, `pingFail`, or `configFail`.

## Troubleshooting

### Port 8787 is already in use

The simulator window says so and names the port. Another copy is still running, or some other program has 8787.

Close the other window, or start on a different port and set the device **Port** to the same number:

```bat
python coffee_pot_simulator.py --port 8788
```

If you tightened the module permission to port 8787 only, a different port also needs a matching permission change. A `ports` value of `*` does not.

### The browser cannot open the page

- The simulator window must still be open. Closing it stops the pots.
- Use `http://localhost:8787`, not https.
- If you started it with `--port`, use that port in the browser too.

### Windows Firewall

A station and a browser on **this same PC** talk to `localhost`. The firewall does not block that. You do not need a firewall rule for the default setup.

You only need a rule if the station runs on a **different** machine than the simulator:

1. On the simulator PC, start with `python coffee_pot_simulator.py --host 0.0.0.0` so it listens on the network, not only on localhost.
2. Allow inbound TCP **8787** in Windows Firewall on that PC.
3. On the station machine, set the device **Host** to the simulator PC's IP address, not `localhost`. `localhost` would mean the station's own PC.
4. From a browser **on the station PC**, open `http://that-ip:8787`. If the browser cannot see it, the driver cannot either.

### Device shows down

Read **Fault Cause** on the device. The ping method writes a sentence there.

- `SocketPermission` or `access denied` means the module permission is missing. See **Module permissions** above. The browser can still open the page when the device is down for this reason.
- "Could not connect" means the simulator is not running, or host/port do not match the banner in the simulator window.
- "Timed out" on a remote host is usually a firewall or a wrong IP. Confirm with a browser on the station PC first.
- "No such host" means **Host** is not a real name or address.
- Status updates on the ping cycle, not the instant you click. Wait one cycle, or look at the network Ping Monitor.
- The station has to be **running**. An open but stopped station does not ping.
- **Enabled** on the device and on the network must be true. Disabled is a different status than down.

### Device shows fault

- **Pot Id** is blank or is not `breakRoom`, `engineering`, or `trainersDesk`.
- **Host** is blank, or **Port** is outside 1-65535.
- Fault Cause says **HTTP 418**. You started the simulator with `--teapot-pot` for this pot. Start it again with no teapot flag and the device returns to ok.
- The device faults the moment you drop it, before a ping. It is not under the Coffee Pot Network. Move it under that network.

### The palette does not list coffeePotDriver

- Workbench was not restarted after the jar was copied.
- The jar is in a different `modules` folder than the one this Workbench uses.
- The jar failed signature checks. The Workbench or station console has the real sentence. Use the signing setup your New Module tool already uses for your other module.
- The palette was not merged, or the module name in the palette does not match the module you created.

## If the module does not compile

These Java files were written to match the Niagara 4 driver framework and Tridium's published samples. They were **not compiled here**. This environment does not have the Niagara jars. The first compile on your machine is the real check.

- **cannot find symbol: class BDevice / BDeviceNetwork / BDeviceFolder** — the **driver** dependency is missing from the module you created.
- **method getType() is already defined** (or `getHost` / `getPort` / `getPotId`) — the annotation processor generated a second copy of the Slot-o-Matic region. Delete the block between `BEGIN BAJA AUTO GENERATED CODE` and `END BAJA AUTO GENERATED CODE` in that class. Leave `@NiagaraType` and `@NiagaraProperty`. Rebuild.
- **method does not override** on `doPing`, `getDeviceType`, or `getDeviceFolderType` — remove that `@Override` only. Read the TODO comment in the class before changing the call.
- **doPing or getDeviceType does not exist** on `javax.baja.driver.BDevice` / `BDeviceNetwork` — your build exposes those methods on `com.tridium.ndriver.BNDevice` and `BNNetwork`. Change the `extends` clause as the TODO in that file says, and add the **ndriver** module as a dependency. Leave the body of `doPing()` as it is.

`pingOk`, `pingFail`, `configOk`, and `configFail` are the driver-framework status methods (down vs fault). `doPing` is the method the ping monitor calls in Tridium's driver samples. Where a method could not be checked against a 4.15 bajadoc jar, the Java file says TODO instead of pretending.

## Episodes 2 through 5

Not in this folder yet.

2. **Proxy points.** A point device extension and a proxy extension poll `GET /pots/{id}` and write temperature, level, brewing, minutes since last brew, and stale into points. `CoffeePotClient` already keeps the response body for that.
3. **Writes.** Start a brew and set the warmer setpoint with `POST /pots/{id}/brew` and `POST /pots/{id}/warmer`.
4. **Discovery.** Device Manager and Point Manager Discover use `GET /pots` to create the three devices and their points.
5. **Polish.** Poll rates, stale and fault on the points (not only on the device), and a small UX widget for the cup.
