import socket;

from .cTransactionalBufferedTCPIPConnection import cTransactionalBufferedTCPIPConnection;
from .cBufferedTCPIPConnectionAcceptor import cBufferedTCPIPConnectionAcceptor;

class cTransactionalBufferedTCPIPConnectionAcceptor(cBufferedTCPIPConnectionAcceptor):
  def foCreateNewConnectionForPythonSocket(
    oSelf,
    oPythonSocket: socket.socket,
  ) -> "cTransactionalBufferedTCPIPConnection":
    return cTransactionalBufferedTCPIPConnection(oPythonSocket, bCreatedLocally = False);

