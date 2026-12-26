import socket;

from .cBufferedTCPIPConnection import cBufferedTCPIPConnection;
from .cTCPIPConnectionAcceptor import cTCPIPConnectionAcceptor;

class cBufferedTCPIPConnectionAcceptor(cTCPIPConnectionAcceptor):
  def foCreateNewConnectionForPythonSocket(
    oSelf,
    oPythonSocket: socket.socket,
  ) -> cBufferedTCPIPConnection:
    return cBufferedTCPIPConnection(oPythonSocket, bCreatedLocally = False);
