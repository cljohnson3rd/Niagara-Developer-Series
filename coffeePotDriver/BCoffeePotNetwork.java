package com.devseries.coffeePotDriver;

import javax.baja.driver.BDeviceFolder;
import javax.baja.driver.BDeviceNetwork;
import javax.baja.nre.annotations.NiagaraType;
import javax.baja.sys.Sys;
import javax.baja.sys.Type;

/**
 * The coffee pot network.
 *
 * Drop one of these under the station's Drivers container. Each child device
 * is one pot. Episode 1 does not add network-level properties: host, port, and
 * pot id live on the device, because each pot could in theory be on its own
 * simulator. The sample station points every device at localhost:8787 and
 * uses pot id to pick break room, engineering, or the trainer's desk.
 *
 * BDeviceNetwork already gives us the slots a driver network always has:
 * status, enabled, fault cause, health, and the ping monitor. The ping
 * monitor is what calls BCoffeePotDevice.doPing() on a timer. We do not
 * re-declare those slots here.
 *
 * TODO (confirm in the 4.15 bajadoc for javax.baja.driver.BDeviceNetwork):
 * getDeviceType() and getDeviceFolderType() are the methods the Device
 * Manager uses when you click New. Tridium's published traffic-driver sample
 * overrides both on BNNetwork, which extends BDeviceNetwork. If javac says
 * a method does not override a superclass method, remove @Override. If it
 * says the method is not on BDeviceNetwork at all, extend
 * com.tridium.ndriver.BNNetwork instead and add the ndriver module as a
 * dependency. Do not invent a third method to make it compile.
 */
@NiagaraType
public class BCoffeePotNetwork extends BDeviceNetwork {
//region /*+ ------------ BEGIN BAJA AUTO GENERATED CODE ------------ +*/
//@formatter:off
/*@ $com.devseries.coffeePotDriver.BCoffeePotNetwork(0)1.0$ @*/
/* Teaching copy of the Slot-o-Matic region. A 4.15 build rewrites this block. */

  //region Type

  @Override
  public Type getType() { return TYPE; }
  public static final Type TYPE = Sys.loadType(BCoffeePotNetwork.class);

  //endregion Type

//@formatter:on
//endregion /*+ ------------ END BAJA AUTO GENERATED CODE -------------- +*/

  /**
   * Device Manager "New" creates this type.
   */
  @Override
  public Type getDeviceType() {
    return BCoffeePotDevice.TYPE;
  }

  /**
   * "New Folder" creates a stock device folder. A custom folder class is not
   * needed until a later episode wants folder-level behavior.
   */
  @Override
  public Type getDeviceFolderType() {
    return BDeviceFolder.TYPE;
  }
}
