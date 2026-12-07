package com.devseries.coffeePotDriver;

import javax.baja.driver.BDevice;
import javax.baja.nre.annotations.NiagaraProperty;
import javax.baja.nre.annotations.NiagaraType;
import javax.baja.sys.Flags;
import javax.baja.sys.Property;
import javax.baja.sys.Sys;
import javax.baja.sys.Type;

import java.util.logging.Logger;

/**
 * One coffee pot.
 *
 * Episode 1 has one job: ping the simulator and set this device's status.
 *
 *   ok     - health and the pot both answered HTTP 200. pingOk() clears down.
 *   down   - nothing answered (simulator stopped, wrong host, firewall).
 *            pingFail() sets down.
 *   fault  - the settings are nonsense, the pot id is not one of the three,
 *            or the simulator answered HTTP 418 I'm a teapot.
 *            configFail() sets fault. We also call pingOk() on 418 and on an
 *            unknown pot, because the server did answer: it is not "down".
 *
 * The network's Ping Monitor calls doPing() every few seconds on its own
 * thread. Do the HTTP call right here. That is the pattern in Tridium's
 * driver samples. Do not spawn another thread.
 *
 * Defaults are localhost, port 8787, and pot id breakRoom, matching the
 * simulator. A device you just dropped should go ok if the simulator is running.
 *
 * TODO (confirm in the 4.15 bajadoc):
 *   javax.baja.driver.BDevice.doPing()
 *   javax.baja.driver.BDevice.pingOk()
 *   javax.baja.driver.BDevice.pingFail(String)
 *   javax.baja.driver.BDevice.configOk()
 *   javax.baja.driver.BDevice.configFail(String)
 *   javax.baja.driver.BDevice.getNetworkType()
 * pingOk, pingFail, configOk, and configFail are described in the Niagara
 * Driver Framework guide (status: down vs fault). doPing() is the callback
 * Tridium's NDriver samples override (the ping monitor calls it). If javac
 * says doPing() does not override, the callback on your build is on
 * com.tridium.ndriver.BNDevice instead. Extend that class and add the
 * ndriver module as a dependency. Keep the body of doPing() the same.
 */
@NiagaraType
@NiagaraProperty(name = "host", type = "String", defaultValue = "\"localhost\"", flags = Flags.SUMMARY)
@NiagaraProperty(name = "port", type = "int", defaultValue = "8787", flags = Flags.SUMMARY)
@NiagaraProperty(name = "potId", type = "String", defaultValue = "\"breakRoom\"", flags = Flags.SUMMARY)

public class BCoffeePotDevice extends BDevice {
//region /*+ ------------ BEGIN BAJA AUTO GENERATED CODE ------------ +*/
//@formatter:off
/*@ $com.devseries.coffeePotDriver.BCoffeePotDevice(0)1.0$ @*/
/* Teaching copy of the Slot-o-Matic region. A 4.15 build rewrites this block. */

  //region Property "host"

  /**
   * Slot for the {@code host} property.
   * @see #getHost
   * @see #setHost
   */
  public static final Property host = newProperty(Flags.SUMMARY, "localhost", null);

  /**
   * Get the {@code host} property.
   * @see #host
   */
  public String getHost() { return getString(host); }

  /**
   * Set the {@code host} property.
   * @see #host
   */
  public void setHost(String v) { setString(host, v, null); }

  //endregion Property "host"

  //region Property "port"

  /**
   * Slot for the {@code port} property.
   * @see #getPort
   * @see #setPort
   */
  public static final Property port = newProperty(Flags.SUMMARY, 8787, null);

  /**
   * Get the {@code port} property.
   * @see #port
   */
  public int getPort() { return getInt(port); }

  /**
   * Set the {@code port} property.
   * @see #port
   */
  public void setPort(int v) { setInt(port, v, null); }

  //endregion Property "port"

  //region Property "potId"

  /**
   * Slot for the {@code potId} property.
   * @see #getPotId
   * @see #setPotId
   */
  public static final Property potId = newProperty(Flags.SUMMARY, "breakRoom", null);

  /**
   * Get the {@code potId} property.
   * @see #potId
   */
  public String getPotId() { return getString(potId); }

  /**
   * Set the {@code potId} property.
   * @see #potId
   */
  public void setPotId(String v) { setString(potId, v, null); }

  //endregion Property "potId"

  //region Type

  @Override
  public Type getType() { return TYPE; }
  public static final Type TYPE = Sys.loadType(BCoffeePotDevice.class);

  //endregion Type

//@formatter:on
//endregion /*+ ------------ END BAJA AUTO GENERATED CODE -------------- +*/

  /** Same port the simulator listens on if you start it with no arguments. */
  public static final int DEFAULT_PORT = 8787;

  private static final Logger LOG = Logger.getLogger("coffeePotDriver");

  /**
   * The framework checks this so a coffee pot device cannot be dropped under
   * some other driver's network. Those land in fault on their own.
   */
  @Override
  public Type getNetworkType() {
    return BCoffeePotNetwork.TYPE;
  }

  /**
   * Called by the network Ping Monitor. Runs on the ping thread.
   */
  @Override
  public void doPing() {
    String deviceHost = getHost() == null ? "" : getHost().trim();
    int devicePort = getPort();
    String id = getPotId() == null ? "" : getPotId().trim();

    if (deviceHost.length() == 0 || devicePort < 1 || devicePort > 65535) {
      configFail("Set host to the simulator PC and port to a number from 1 to 65535. The simulator default is localhost:" + DEFAULT_PORT + ".");
      LOG.info("Coffee pot fault: host or port is not usable.");
      return;
    }
    if (id.length() == 0) {
      configFail("Set pot id to breakRoom, engineering, or trainersDesk.");
      LOG.info("Coffee pot fault: pot id is empty.");
      return;
    }

    // Settings are usable. Clear a fault left over from an earlier ping.
    // A new fault below (418, unknown pot) sets it again before we return.
    configOk();

    CoffeePotClient.Response health = CoffeePotClient.get(deviceHost, devicePort, "/health");
    if (!health.reachedServer()) {
      markDown(health.error);
      return;
    }
    if (health.statusCode != 200) {
      markDown("Health check returned HTTP " + health.statusCode + ".");
      return;
    }

    CoffeePotClient.Response pot = CoffeePotClient.get(deviceHost, devicePort, "/pots/" + id);
    if (!pot.reachedServer()) {
      markDown(pot.error);
      return;
    }
    if (pot.statusCode == 200) {
      pingOk();
      return;
    }
    if (pot.statusCode == 418) {
      // Communication worked, so this is not "down". The pot refused to be
      // a coffee pot. That is a fault, which is the status episode 1 uses
      // for "the device answered, and the answer is no".
      pingOk();
      configFail("HTTP 418 I'm a teapot. The simulator was started with --teapot-pot " + id + ".");
      LOG.info("Coffee pot " + id + " fault: HTTP 418");
      return;
    }
    if (pot.statusCode == 404) {
      pingOk();
      configFail("No pot named \"" + id + "\". Use breakRoom, engineering, or trainersDesk.");
      LOG.info("Coffee pot fault: unknown pot id " + id);
      return;
    }

    markDown("Reading pot " + id + " returned HTTP " + pot.statusCode + ".");
  }

  private void markDown(String reason) {
    pingFail(reason);
    LOG.info("Coffee pot down: " + reason);
  }
}
