import time;

try: # mDebugOutput use is Optional
  from mDebugOutput import ShowDebugOutput, fShowDebugOutput;
except ModuleNotFoundError as oException:
  if oException.args[0] != "No module named 'mDebugOutput'":
    raise;
  ShowDebugOutput = lambda fx: fx; # NOP
  fShowDebugOutput = lambda x, s0 = None: x; # NOP

from mNotProvided import (
  fAssertType,
  zNotProvided,
);

from .cTCPIPConnection import cTCPIPConnection;
from .mExceptions import (
  cTCPIPConnectionDisconnectedException,
  cTCPIPConnectionShutdownException,
  cTCPIPDataTimeoutException,
);

# We cannot use select.select to wait for data to be available for reading
# for secure connections, 
gnAreBytesAvailableForReadingForSecureConnectionsPollIntervalInSeconds = 0.1; 

class cBufferedTCPIPConnection(cTCPIPConnection):
  """
  Extends cTCPIPConnection to add buffered reading.
  Only reads are buffered; writes are not.
  If the connection is passively shutdown or disconnected (e.g. by the remote
  or network issues), bytes can still be read from the buffer until it is empty.
  If the connection is actively shutdown or disconnected, the read buffer is
  discarded and no further reads will be possible.
  """
  
  @classmethod
  @ShowDebugOutput
  def faoWaitUntilBytesAreAvailableForReadingOrShutdown(
    cClass: type,
    aoConnections: list["cBufferedTCPIPConnection"],
    *,
    n0WaitTimeoutInSeconds: float | int | None = None,
  ) -> list["cBufferedTCPIPConnection"]:
    """
    Wait until at least one byte is available for reading on one of the
    connections or one of the connection is shutdown for reading, or the
    timeout occurs. Returns the list of connections that have bytes available
    for reading and/or are shutdown for reading.
    """
    fAssertType("aoConnections", aoConnections, [cBufferedTCPIPConnection]);
    fAssertType("n0WaitTimeoutInSeconds", n0WaitTimeoutInSeconds, int, float, None);
    # select.select does not work well on secure sockets, so we use the non-secure sockets
    # as proxies; there may be SSL traffic without data being send from the remote end, so
    # we may flag a connection as having data to be read when it has none.
    n0EndTime = time.time() + n0WaitTimeoutInSeconds if n0WaitTimeoutInSeconds is not None else None;
    n0WaitTimeoutInSeconds = max(0, n0EndTime - time.time()) if n0EndTime is not None else None;
    aoConnectionsWithBytesAvailableForReadingOrShutdown = [
      oConnection
      for oConnection in aoConnections
      if oConnection.bIsShutdownForReading or oConnection.fbBytesAreAvailableForReading()
    ];
    if len(aoConnectionsWithBytesAvailableForReadingOrShutdown) == 0:
      cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket(
        aoConnections,
        n0WaitTimeoutInSeconds = n0WaitTimeoutInSeconds,
      );
      aoConnectionsWithBytesAvailableForReadingOrShutdown = [
        oConnection
        for oConnection in aoConnections
        if oConnection.bIsShutdownForReading or oConnection.fbBytesAreAvailableForReading()
      ];
      assert aoConnectionsWithBytesAvailableForReadingOrShutdown or n0WaitTimeoutInSeconds is not None, \
          "This is not supposed to be possible";
    return aoConnectionsWithBytesAvailableForReadingOrShutdown;
  
  def __init__(oSelf, *txArguments, **dxArguments):
    """
    Initialize the buffered TCP/IP connection.
    Creates an empty read buffer and initializes the base connection.
    """
    oSelf.__sbReadBuffer = b"";
    super(cBufferedTCPIPConnection, oSelf).__init__(*txArguments, **dxArguments);
  
  def fSecure(
    oSelf,
    oSSLContext: "cSSLContext",
    *,
    n0zTimeoutInSeconds: float | int | None = zNotProvided,
    bzCheckHost: bool | None = zNotProvided,
  ) -> None:
    """
    Secure the connection using the provided SSL context.
    Raises an assertion if the read buffer is not empty.
    """
    fAssertType("n0zTimeoutInSeconds", n0zTimeoutInSeconds, int, float, zNotProvided, None);
    assert len(oSelf.__sbReadBuffer) == 0, \
        "This connection cannot be secured because it has data in its read buffer: %s!" % repr(oSelf.__sbReadBuffer);
    return super(cBufferedTCPIPConnection, oSelf).fSecure(
      oSSLContext,
      n0zTimeoutInSeconds = n0zTimeoutInSeconds,
      bzCheckHost = bzCheckHost,
    );
  
  @property
  def bIsShutdownForReading(oSelf) -> bool:
    """
    Returns True if the connection is shutdown for reading and the buffer is
    empty. Otherwise, returns False until all buffered bytes are read.
    """
    # We'll report that the socket allows reading until all bytes have been read from the
    # socket. After that, we'll let the base class decide.
    return not oSelf.fbBytesAreAvailableForReading() and super(cBufferedTCPIPConnection, oSelf).bIsShutdownForReading;
  
  @property
  def bConnected(oSelf) -> bool:
    """
    Returns True if the connection is still considered connected or if there
    are buffered bytes.
    """
    # We'll report that the socket is connected until all bytes have been read from the
    # socket. After that, we'll let the base class decide.
    return oSelf.fbBytesAreAvailableForReading() or super(cBufferedTCPIPConnection, oSelf).bConnected;

  @ShowDebugOutput
  def fbBytesAreAvailableForReading(oSelf) -> bool:
    """
    Check if there are bytes available for reading in the buffer or from the
    connection.

    Returns:
      bool: True if bytes are available, False otherwise.
    """
    if len(oSelf.__sbReadBuffer) > 0:
      fShowDebugOutput(oSelf, "%d buffered bytes are available for reading" % len(oSelf.__sbReadBuffer));
      return True;
    try:
      oSelf.__sbReadBuffer += super(cBufferedTCPIPConnection, oSelf).fsbReadAvailableBytes(
        u0MaxNumberOfBytes = 1, # We only need one to make sure
      );
    except cTCPIPConnectionShutdownException:
      fShowDebugOutput(oSelf, "Connection shut down; nothing to read.");
      return False;
    except cTCPIPConnectionDisconnectedException:
      fShowDebugOutput(oSelf, "Connection disconnected; nothing to read.");
      return False;
    if len(oSelf.__sbReadBuffer) == 0:
      fShowDebugOutput(oSelf, "0 buffered bytes and nothing to read on the connection.");
      return False;
    if len(oSelf.__sbReadBuffer) > 0:
      fShowDebugOutput(oSelf, "Read %d bytes into buffer." % len(oSelf.__sbReadBuffer));
      return True;
    return False;
  
  @ShowDebugOutput
  def fWaitUntilBytesAreAvailableForReading(oSelf) -> None:
    """
    Block until at least one byte is available for reading in the buffer or the
    connection is shutdown.
    """
    while 1:
      if len(oSelf.__sbReadBuffer) > 0: return;
      try:
        oSelf.__sbReadBuffer += super(cBufferedTCPIPConnection, oSelf).fsbReadAvailableBytes(
          u0MaxNumberOfBytes = 1, # We only need one to make sure
        );
      except cTCPIPConnectionShutdownException:
        break;

  @ShowDebugOutput
  def fbWaitUntilBytesAreAvailableForReading(
    oSelf,
    *,
    n0TimeoutInSeconds: float | int | None = None,
  ) -> bool:
    """
    Wait until at least one byte is available for reading or timeout occurs.
    Returns True if bytes are available, False otherwise.
    """
    while 1:
      if len(oSelf.__sbReadBuffer) > 0:
        return True;
      oSelf.__sbReadBuffer += super(cBufferedTCPIPConnection, oSelf).fsbReadAvailableBytes(
        u0MaxNumberOfBytes = 1, # We only need one to make sure
        n0TimeoutInSeconds = n0TimeoutInSeconds,
      );
      return len(oSelf.__sbReadBuffer) > 0;

  @ShowDebugOutput
  def fsbReadAvailableBytes(
    oSelf,
    *,
    u0MaxNumberOfBytes: int | None = None,
    n0TimeoutInSeconds: float | int | None = None,
  ) -> bytes:
    """
    Read all bytes from the buffer and which are currently available on the
    connection, or until the maximum number of bytes is reach, if provided.
    This function does not wait for more bytes if none or currently available
    on the connection.

    Args:
      u0MaxNumberOfBytes (int|None): Maximum number of bytes to read, or all if None.
      n0TimeoutInSeconds (float|int|None): Optional timeout.

    Returns:
      bytes: Bytes read from the buffer or connection.

    Raises:
      cTCPIPConnectionDisconnectedException
      cTCPIPConnectionShutdownException
    """
    fAssertType("u0MaxNumberOfBytes", u0MaxNumberOfBytes, int, None);
    fAssertType("n0TimeoutInSeconds", n0TimeoutInSeconds, int, float, None);
    if u0MaxNumberOfBytes is not None and len(oSelf.__sbReadBuffer) > 0:
      if u0MaxNumberOfBytes < len(oSelf.__sbReadBuffer):
        # If we have enough bytes buffered, we can return them:
        sbBytes = oSelf.__sbReadBuffer[:u0MaxNumberOfBytes];
        oSelf.__sbReadBuffer = oSelf.__sbReadBuffer[u0MaxNumberOfBytes:];
        return sbBytes;
      # We need to read less because we have some in the buffer
      u0MaxNumberOfBytes -= len(oSelf.__sbReadBuffer);
    try:
      oSelf.__sbReadBuffer += super(cBufferedTCPIPConnection, oSelf).fsbReadAvailableBytes(
        u0MaxNumberOfBytes = u0MaxNumberOfBytes,
        n0TimeoutInSeconds = n0TimeoutInSeconds,
      );
    except (cTCPIPConnectionDisconnectedException, cTCPIPConnectionShutdownException):
      # If we have no bytes in the buffer and we cannot read bytes because the
      # connection was shut down or disconnected, throw the relevant exception.
      # Otherwise, we will return the bytes in the buffer.
      if len(oSelf.__sbReadBuffer) == 0:
        raise;
    if u0MaxNumberOfBytes is None:
      sbBytes = oSelf.__sbReadBuffer;
      oSelf.__sbReadBuffer = b"";
    else:
      sbBytes = oSelf.__sbReadBuffer[:u0MaxNumberOfBytes];
      oSelf.__sbReadBuffer = oSelf.__sbReadBuffer[u0MaxNumberOfBytes:];
    return sbBytes;
  
  @ShowDebugOutput
  def fsbReadBytesUntilShutdown(
    oSelf,
    *,
    u0MaxNumberOfBytes: int | None = None,
    n0TimeoutInSeconds: float | int | None = None,
  ) -> bytes:
    """
    Read all bytes from the buffer and the connection until shutdown or the
    maximum number of bytes is reached.

    Args:
      u0MaxNumberOfBytes (int|None): Maximum number of bytes to read, or all if None.
      n0TimeoutInSeconds (float|int|None): Optional timeout.

    Returns:
      bytes: Bytes read up to shutdown or the specified limit.
    """
    sbBytes = oSelf.__sbReadBuffer;
    oSelf.__sbReadBuffer = b"";
    return sbBytes + super(cBufferedTCPIPConnection, oSelf).fsbReadBytesUntilShutdown(
      u0MaxNumberOfBytes = u0MaxNumberOfBytes,
      n0TimeoutInSeconds = n0TimeoutInSeconds,
    );
  
  def __fReadBytesIntoBuffer(
    oSelf,
    *,
    uMinNumberOfBytes: int,
    n0EndTime: float | None,
    n0TimeoutInSeconds: float | int | None,
  ) -> None:
    """
    Read data until at least the requested number of bytes is in the buffer.
    If a timeout is provided and it occurs before the requested number of
    bytes is read, a cTCPIPDataTimeoutException is raised.
    If the connection is shutdown or disconnected, a
    cTCPIPConnectionShutdownException or cTCPIPConnectionDisconnectedException
    is raised.
    """
    while len(oSelf.__sbReadBuffer) < uMinNumberOfBytes:
      if n0TimeoutInSeconds:
        nRemainingWaitTimeInSeconds = max(0, n0EndTime - time.time());
        if (
          not oSelf.fbWaitUntilBytesAreAvailableForReading(
            n0TimeoutInSeconds = nRemainingWaitTimeInSeconds
          )
          and not oSelf.bIsShutdownForReading
        ):
          raise cTCPIPDataTimeoutException(
            "Timeout on connection %s while reading after %s seconds." % (
              oSelf.fsGetEndPointsAndDirection(),
              n0TimeoutInSeconds,
            ),
            ozConnection = oSelf,
            nzTimeoutInSeconds = n0TimeoutInSeconds, # should never be None in this code path.
          );
      else:
        oSelf.fWaitUntilBytesAreAvailableForReading();
      sbBytesRead = super(cBufferedTCPIPConnection, oSelf).fsbReadAvailableBytes();
      oSelf.__sbReadBuffer += sbBytesRead;
    fShowDebugOutput(oSelf, "Read bytes to make sure there are at least %d bytes resulted in a %d byte buffer." % \
        (uMinNumberOfBytes, len(oSelf.__sbReadBuffer)));
  
  @ShowDebugOutput
  def fsbReadBytes(
    oSelf,
    uNumberOfBytes: int,
    *,
    n0TimeoutInSeconds: float | int | None = None,
  ) -> bytes:
    fAssertType("uNumberOfBytes", uNumberOfBytes, int);
    fAssertType("n0TimeoutInSeconds", n0TimeoutInSeconds, int, float, None);
    # Read data until at least the requested number of bytes is in the buffer.
    # Returns the requested number of bytes, which are removed from the buffer.
    # Can throw a timeout, shutdown or disconnected exception.
    n0EndTime = time.time() + n0TimeoutInSeconds if n0TimeoutInSeconds else None;
    oSelf.__fReadBytesIntoBuffer(
      uMinNumberOfBytes = uNumberOfBytes,
      n0EndTime = n0EndTime,
      n0TimeoutInSeconds = n0TimeoutInSeconds
    );
    sbBytes = oSelf.__sbReadBuffer[:uNumberOfBytes];
    oSelf.__sbReadBuffer = oSelf.__sbReadBuffer[uNumberOfBytes:];
    return sbBytes;
  
  @ShowDebugOutput
  def fsb0ReadUntilMarker(
    oSelf,
    sbMarker: bytes,
    *,
    u0MaxNumberOfBytes: int | None = None,
    n0TimeoutInSeconds: float | int | None = None,
  ) -> bytes | None:
    """
    Read data into the buffer until the marker is found or the max number of
    bytes is reached.

    Args:
      sbMarker (bytes): Marker to search for.
      u0MaxNumberOfBytes (int|None): Maximum number of bytes to search.
      n0TimeoutInSeconds (float|int|None): Optional timeout.

    Returns:
      bytes|None: Bytes up to and including the marker, or None if not found.

    Raises:
      cTCPIPConnectionDisconnectedException
      cTCPIPConnectionShutdownException
      cTCPIPDataTimeoutException
    """
    fAssertType("sbMarker", sbMarker, bytes);
    fAssertType("u0MaxNumberOfBytes", u0MaxNumberOfBytes, int, None);
    fAssertType("n0TimeoutInSeconds", n0TimeoutInSeconds, int, float, None);
    n0EndTime = time.time() + n0TimeoutInSeconds if n0TimeoutInSeconds else None;
    uMarkerSize = len(sbMarker);
    assert u0MaxNumberOfBytes is None or u0MaxNumberOfBytes >= uMarkerSize, \
        "It is impossible to find %d bytes without reading more than %d bytes" % (uMarkerSize, u0MaxNumberOfBytes);
    uNextFindStartIndex = 0;
    while 1:
      # We need to read enough bytes to be able to start another search (i.e. one).
      uMinNumberOfBytesNeededInBuffer = uNextFindStartIndex + uMarkerSize;
      oSelf.__fReadBytesIntoBuffer(
        uMinNumberOfBytes = uMinNumberOfBytesNeededInBuffer,
        n0EndTime = n0EndTime,
        n0TimeoutInSeconds = n0TimeoutInSeconds,
      );
      # If the marker can be found stop looking.
      uStartIndex = oSelf.__sbReadBuffer.find(sbMarker, uNextFindStartIndex, u0MaxNumberOfBytes);
      if uStartIndex != -1:
        uEndIndex = uStartIndex + uMarkerSize;
        assert u0MaxNumberOfBytes is None or uEndIndex <= u0MaxNumberOfBytes, \
            "The code above should have only found the marker within the max number of bytes, but it was found outside it!";
        sbBytes = oSelf.__sbReadBuffer[:uEndIndex];
        oSelf.__sbReadBuffer = oSelf.__sbReadBuffer[uEndIndex:];
        return sbBytes;
      # The next find operation will not need to scan the entire buffer again:
      uNextFindStartIndex = len(oSelf.__sbReadBuffer) - uMarkerSize + 1;
      uNextFindEndIndex = uNextFindStartIndex + uMarkerSize;
      # If the marker cannot be found within the max number of bytes, return None;
      if u0MaxNumberOfBytes is not None and uNextFindEndIndex > u0MaxNumberOfBytes:
        return None;
  
  def fShutdownForReading(oSelf) -> None:
    """
    Shutdown the connection for reading and discard any buffered data.
    """
    super(cBufferedTCPIPConnection, oSelf).fShutdownForReading();
    oSelf.__sbReadBuffer = b""; # Whatever is buffered is discarded
  
  def fShutdown(oSelf) -> None:
    """
    Shutdown the connection for both reading and writing and discard any
    buffered data.
    """
    super(cBufferedTCPIPConnection, oSelf).fShutdown();
    oSelf.__sbReadBuffer = b""; # Whatever is buffered is discarded
  
  def fDisconnect(oSelf) -> None:
    """
    Disconnect the connection and discard any buffered data.
    """
    super(cBufferedTCPIPConnection, oSelf).fDisconnect();
    oSelf.__sbReadBuffer = b""; # Whatever is buffered is discarded
  
  def fasGetDetails(oSelf) -> list[str]:
    """
    Get a list of details about the connection, including the number of
    buffered bytes if any.
    """
    asDetails = super(cBufferedTCPIPConnection, oSelf).fasGetDetails();
    uBufferedBytes = len(oSelf.__sbReadBuffer) if oSelf.__sbReadBuffer else 0;
    if uBufferedBytes > 0:
      asDetails.append("%d bytes buffered" % uBufferedBytes);
    return asDetails;
