import select, socket, time;
from contextlib import contextmanager;
from unittest.mock import patch;

from mTCPIPConnection import cBufferedTCPIPConnection, cTCPIPConnection, cTCPIPConnectionDisconnectedException;

@contextmanager
def ftoLocalConnection(cConnection):
  with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as oListener:
    oListener.bind(("127.0.0.1", 0));
    oListener.listen(1);
    with socket.create_connection(oListener.getsockname(), timeout = 5) as oClient:
      oServerSocket, _ = oListener.accept();
      oConnection = cConnection(oServerSocket);
      try:
        yield (oClient, oConnection);
      finally:
        oConnection.fStop();

def fTestAlreadyBufferedReadWait():
  with ftoLocalConnection(cBufferedTCPIPConnection) as (oClient, oConnection):
    oClient.sendall(b"buffered");
    assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket([oConnection], n0WaitTimeoutInSeconds = 2) == [oConnection];
    assert oConnection.fbBytesAreAvailableForReading();
    assert cBufferedTCPIPConnection.faoWaitUntilBytesAreAvailableForReadingOrShutdown(
      [oConnection], n0WaitTimeoutInSeconds = 2,
    ) == [oConnection];
    assert oConnection.fsbReadAvailableBytes() == b"buffered";

def fTestShutdownReadWait():
  with ftoLocalConnection(cTCPIPConnection) as (_, oShutdownConnection):
    with ftoLocalConnection(cTCPIPConnection) as (oClient, oReadyConnection):
      oShutdownConnection.fShutdownForReading();
      assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket(
        [oShutdownConnection], n0WaitTimeoutInSeconds = 2,
      ) == [oShutdownConnection];
      oClient.sendall(b"ready");
      assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket(
        [oReadyConnection], n0WaitTimeoutInSeconds = 2,
      ) == [oReadyConnection];
      assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket(
        [oShutdownConnection, oReadyConnection], n0WaitTimeoutInSeconds = 2,
      ) == [oShutdownConnection, oReadyConnection];

def fTestZeroTimeoutReadWait():
  with ftoLocalConnection(cBufferedTCPIPConnection) as (_, oConnection):
    nStartTime = time.monotonic();
    assert cTCPIPConnection.faoWaitUntilReadEventOnPythonSocket([oConnection], n0WaitTimeoutInSeconds = 0) == [];
    assert cBufferedTCPIPConnection.faoWaitUntilBytesAreAvailableForReadingOrShutdown(
      [oConnection], n0WaitTimeoutInSeconds = 0,
    ) == [];
    assert time.monotonic() - nStartTime < 1;

def fTestReadDuringDisconnect():
  for (uCloseOnSelect, bSendData, bRaiseReset) in (
    (1, True, False), (2, True, False), (2, False, False), (2, True, True),
  ):
    with ftoLocalConnection(cTCPIPConnection) as (oClient, oConnection):
      oSocket = oConnection._cTCPIPConnection__oPythonSocket;
      if bSendData:
        oClient.sendall(b"data");
      else:
        oClient.shutdown(socket.SHUT_WR);
      assert select.select([oSocket], [], [], 5)[0];
      asbReadEvents = [];
      oConnection.fAddCallback("read bytes", lambda oSender, *, sbBytes: asbReadEvents.append(sbBytes));
      fOriginalSelect = select.select;
      auSelectCalls = [0];
      def fSelect(*txArguments):
        auSelectCalls[0] += 1;
        if auSelectCalls[0] == uCloseOnSelect:
          oSocket.close();
          if bRaiseReset:
            raise ConnectionResetError("connection reset");
        return fOriginalSelect(*txArguments);

      with patch.object(select, "select", side_effect = fSelect):
        if uCloseOnSelect == 2 and bSendData:
          assert oConnection.fsbReadAvailableBytes(u0MaxNumberOfBytes = 4) == b"data";
          assert asbReadEvents == [b"data"];
        else:
          try:
            oConnection.fsbReadAvailableBytes(u0MaxNumberOfBytes = 4);
          except cTCPIPConnectionDisconnectedException:
            pass;
          else:
            raise AssertionError("Expected a disconnected exception");
          assert not asbReadEvents;
      assert auSelectCalls[0] == uCloseOnSelect;
      assert oConnection.bTerminated and oConnection.fbWait(1);

  for uErrorOnSelect in (1, 2):
    with ftoLocalConnection(cTCPIPConnection) as (oClient, oConnection):
      oClient.sendall(b"x");
      assert select.select([oConnection._cTCPIPConnection__oPythonSocket], [], [], 5)[0];
      fOriginalSelect = select.select;
      auSelectCalls = [0];
      def fSelect(*txArguments):
        auSelectCalls[0] += 1;
        if auSelectCalls[0] == uErrorOnSelect:
          raise ValueError("unrelated error");
        return fOriginalSelect(*txArguments);

      with patch.object(select, "select", side_effect = fSelect):
        try:
          oConnection.fsbReadAvailableBytes(u0MaxNumberOfBytes = 1);
        except ValueError as oException:
          assert str(oException) == "unrelated error";
        else:
          raise AssertionError("Expected unrelated ValueError to propagate");

def fTestReadWait():
  fTestAlreadyBufferedReadWait();
  fTestShutdownReadWait();
  fTestZeroTimeoutReadWait();
  fTestReadDuringDisconnect();

if __name__ == "__main__":
  fTestReadWait();
