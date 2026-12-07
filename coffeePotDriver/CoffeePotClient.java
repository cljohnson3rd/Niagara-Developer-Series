package com.devseries.coffeePotDriver;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.ConnectException;
import java.net.HttpURLConnection;
import java.net.NoRouteToHostException;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.net.UnknownHostException;

/**
 * One HTTP GET, used by the device ping.
 *
 * This is ordinary Java. It is not a Niagara component, so it does not show
 * up in a palette and it has no slots.
 *
 * HttpURLConnection is the JDK client that has been in Java since long before
 * Niagara 4. Niagara 4 stations run on Java 8, which does not have the newer
 * java.net.http.HttpClient. We stay with the JDK so episode 1 has one request
 * method you can read top to bottom.
 *
 * The station security manager will refuse this call unless the module you
 * created requests NETWORK_COMMUNICATION. That setup is in the README.
 */
public final class CoffeePotClient {

  /** Stop waiting after this many milliseconds so a dead host cannot stall the ping thread. */
  private static final int TIMEOUT_MS = 3000;

  /** What one GET returned. statusCode is 0 when we never got an HTTP status. */
  public static final class Response {
    public final int statusCode;
    public final String body;
    /** Null when the server answered. A short sentence when it did not. */
    public final String error;

    public Response(int statusCode, String body, String error) {
      this.statusCode = statusCode;
      this.body = body == null ? "" : body;
      this.error = error;
    }

    public boolean reachedServer() {
      return error == null;
    }
  }

  private CoffeePotClient() {}

  /**
   * GET http://host:port/path.
   * path must start with "/".
   * Never throws: the device turns a failure into pingFail.
   */
  public static Response get(String host, int port, String path) {
    HttpURLConnection connection = null;
    try {
      URL url = new URL("http", host, port, path);
      connection = (HttpURLConnection) url.openConnection();
      connection.setRequestMethod("GET");
      connection.setConnectTimeout(TIMEOUT_MS);
      connection.setReadTimeout(TIMEOUT_MS);
      connection.setInstanceFollowRedirects(false);

      int code = connection.getResponseCode();
      InputStream stream = code >= 400 ? connection.getErrorStream() : connection.getInputStream();
      // Episode 1 only looks at the status code. The body is kept so episode 2
      // can parse the pot JSON without rewriting this method.
      String body = readLimited(stream);
      return new Response(code, body, null);
    }
    catch (Exception e) {
      return new Response(0, "", describe(host, port, e));
    }
    finally {
      if (connection != null) {
        connection.disconnect();
      }
    }
  }

  private static String describe(String host, int port, Exception e) {
    String where = host + ":" + port;
    if (e instanceof UnknownHostException) {
      return "No such host \"" + host + "\".";
    }
    if (e instanceof SocketTimeoutException) {
      return "Timed out talking to " + where + ". Check the host, the port, and the firewall.";
    }
    if (e instanceof ConnectException) {
      return "Could not connect to " + where + ". Start the coffee pot simulator and leave its window open.";
    }
    if (e instanceof NoRouteToHostException) {
      return "No route to " + where + ". Check the host address and the firewall.";
    }
    // Tridium's Niagara 4 security notes show HttpURLConnection failing like this
    // when the module never requested NETWORK_COMMUNICATION.
    if (e instanceof java.security.AccessControlException) {
      return "Station security blocked the socket (" + e.getMessage()
          + "). Request NETWORK_COMMUNICATION in module-permissions.xml and rebuild.";
    }
    String message = e.getMessage();
    if (message == null || message.length() == 0) {
      message = e.getClass().getSimpleName();
    }
    return "Could not reach " + where + ". " + message;
  }

  private static String readLimited(InputStream in) throws Exception {
    if (in == null) {
      return "";
    }
    try {
      ByteArrayOutputStream buffer = new ByteArrayOutputStream();
      byte[] chunk = new byte[1024];
      int total = 0;
      int n;
      while ((n = in.read(chunk)) >= 0 && total < 8192) {
        buffer.write(chunk, 0, n);
        total += n;
      }
      return buffer.toString("UTF-8");
    }
    finally {
      in.close();
    }
  }
}
