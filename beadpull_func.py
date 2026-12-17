import pyvisa, re
import time
import numpy as np
import socket


# ============================================================================
# PNA related functions
# ============================================================================
def list_all_cal_sets(instrument, channel):
    """
    Queries the instrument and returns a list of all available
    calibration set names and GUIDs for the specified channel.
    """
    print(f"\n--- Fetching all calibration sets on Channel {channel} ---")
    try:
        # Get both names and GUIDs. 
        # eg: '"CalSetA","CalSetB"','"GUID1","GUID2"'
        name_response = instrument.query(f":SENS{channel}:CORR:CSET:CAT? NAME")
        cal_names = [name.strip().strip('"') for name in name_response.split(',')]

        # Query for GUIDs
        guid_response = instrument.query(f":SENS{channel}:CORR:CSET:CAT? GUID")
        cal_guids = [guid.strip().strip('"') for guid in guid_response.split(',')]
        
        cal_sets = list(zip(cal_names, cal_guids))

        if cal_sets and cal_sets[0] != ('', ''):
            print("Available Calibration Sets (Name - GUID):")
            for name, guid in cal_sets:
                print(f"{name} -- {guid}")
            return cal_sets
        else:
            print("No calibration sets found on the instrument.")
            return []

    except pyvisa.errors.VisaIOError as e:
        print(f"VISA Error while listing calibration sets: {e}")
        return []
    

def load_cal_by_GUID(instrument, channel, GUID):
    """
    Loads a calibration set by its GUID for the specified channel.
    """
    print(f"\n--- Loading calibration set '{GUID}' on Channel {channel} ---")
    try:
        instrument.write(f":SENS{channel}:CORR:CSET:GUID '{GUID}'")
        print(f"Command sent: Calibration set '{GUID}' should now be active.")

        time.sleep(2)  
        # Verify by querying the current calibration set
        response = instrument.query(f":SENS{channel}:CORR:CSET:NAME?")
        current_cal = response.strip().strip('"')

        print(f"\nCurrent calibration set on Channel {channel}: '{current_cal}'")
    except pyvisa.errors.VisaIOError as e:
        print(f"VISA Error while loading calibration set: {e}")


def current_cal_set(instrument, channel, verbose=False):
    """
    Queries and returns the name of the currently loaded calibration set for the specified channel.
    """
    if verbose:
        print(f"\n--- Querying current calibration set on Channel {channel} ---")
    try:
        response = instrument.query(f":SENS{channel}:CORR:CSET:NAME?")
        current_cal = response.strip().strip('"')
        print(f"Current calibration set on Channel {channel}: '{current_cal}'")
        return current_cal
    except pyvisa.errors.VisaIOError as e:
        print(f"VISA Error while querying current calibration set: {e}")
        return None
    

def execute_pna_command(instrument, command, verbose=False):
    """
    Sends a command string to the PNA and returns the response.
    This function can be used for any SCPI command.
    """
    print(f"\n--- Executing command: '{command}' ---")
    try:
        if '?' in command:
            # use query()
            response = instrument.query(command).strip()
            if verbose:
                print(f"Response: '{response}'")
            return response
        else:
            # use write()
            instrument.write(command)
            if verbose:
                print("Command sent successfully.")
            return None
    except pyvisa.errors.VisaIOError as e:
        print(f"VISA Error while executing command: {e}")
        return None


def construct_frequency_array(instrument, channel):
    """
    Queries the PNA for sweep parameters and constructs a frequency array.
    """
    print(f"\n--- Constructing frequency array for Channel {channel} ---")
    try:
        f_start = float(instrument.query(f":SENS{channel}:FREQ:STAR?").strip())
        f_stop  = float(instrument.query(f":SENS{channel}:FREQ:STOP?").strip())
        npts    = int(instrument.query(f":SENS{channel}:SWE:POIN?").strip())
        
        # Use numpy to create the frequency array
        freqs = np.linspace(f_start, f_stop, npts)
        
        print(f"Frequency array constructed from {f_start/1e9:.6f} GHz to {f_stop/1e9:.6f} GHz with {npts} points.")
        return freqs
        
    except pyvisa.errors.VisaIOError as e:
        print(f"VISA Error while constructing frequency array: {e}")
        return None


def get_data(instrument, data_type="FDATA", verbose=False):
    """
    Fetches data from the PNA and formats it based on the specified type.
    
    Args:
        instrument (pyvisa.resources.Resource): The connected pyvisa instrument.
        channel (int): The channel number on the PNA.
        data_type (str): The data format to retrieve. Can be "FDATA" or "SDATA".
        
    Returns:
        list or None: A list of magnitude (FDATA) or raw complex numbers (SDATA).
    """
    if verbose:
        print(f"\n--- Getting {data_type} ---")
    try:
        raw_data_string = execute_pna_command(instrument, f"CALC:DATA? {data_type}", verbose=verbose)
        
        if raw_data_string is None:
            return None
            
        vals = [float(x) for x in raw_data_string.split(",")]
        
        if data_type == "SDATA":
            # Unformatted data comes in real/imaginary pairs
            sdata = [complex(vals[i], vals[i+1]) for i in range(0, len(vals), 2)]
            if verbose:
                print(f"SDATA retrieved and formatted into {len(sdata)} complex numbers.")
            real = [vals[i]   for i in range(0, len(vals), 2)]
            imag = [vals[i+1] for i in range(0, len(vals), 2)]
            return real, imag, sdata
        elif data_type == "FDATA":
            # Formatted data is a simple list of floats
            if verbose:
                print(f"FDATA retrieved and formatted into {len(vals)} floats.")
            return vals
        else:
            print(f"Error: Unsupported data_type '{data_type}'. Please use 'FDATA' or 'SDATA'.")
            return None
            
    except Exception as e:
        print(f"Error getting and formatting data: {e}")
    return None


# ============================================================================
# Stepper motor driver related functions
# ============================================================================

# --- Protocol / defaults ---
ESCL_HEADER = b"\x00\x07"   
TERM_CHAR   = b"\r"
BUFFER_SIZE = 2048
DEFAULT_TIMEOUT = 1  # seconds


def pack_escl(cmd: str | bytes) -> bytes:
    """
    Packs a command into the ESCL protocol format, with header and terminator.
    """
    payload = cmd.encode("ascii") if isinstance(cmd, str) else bytes(cmd)
    # print(f"Packing full ESCL command: {ESCL_HEADER + payload + TERM_CHAR}")
    return ESCL_HEADER + payload + TERM_CHAR


def check_response(resp: bytes) -> bytes:
    """
    Validates and unpacks a received ESCL response.
    """
    if not resp.startswith(ESCL_HEADER) or not resp.endswith(TERM_CHAR):
        raise ValueError(f"Unexpected response framing: {resp!r}")
    return resp[len(ESCL_HEADER):-len(TERM_CHAR)]


def open_tcp_socket(motor_ip: str, motor_port: int, timeout: float = DEFAULT_TIMEOUT) -> socket.socket:
    """
    Establishes a TCP connection to the motor controller.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    print(f"Connecting to motor at {motor_ip}:{motor_port}...")
    try:
        s.connect((motor_ip, motor_port))
        print("Connection successful.")
        return s
    except socket.error as e:
        s.close()
        raise ConnectionRefusedError(f"Could not connect to {motor_ip}:{motor_port}: {e}")

def close_tcp_socket(sock: socket.socket) -> None:
    """
    Gracefully closes a TCP socket.
    """
    try:
        sock.shutdown(socket.SHUT_RDWR)
        sock.close()
    except:
        pass


def send_tcp_cmd(sock: socket.socket, cmd: str | bytes, verbose=True) -> None:
    """
    Sends a command over an established TCP connection.
    """
    if verbose:
        print(f"Sending TCP command: {cmd!r}")
    try:
        sock.sendall(pack_escl(cmd))
    except (BrokenPipeError, ConnectionError, TypeError) as e:
        raise print(f"Failed to send command due to error: {e}")


def _recv_tcp_resp(sock: socket.socket) -> bytes:
    """
    Receives a complete ESCL response from a TCP stream.
    This function handles fragmented messages by reading until the terminator is found.
    """

    buffer = b""
    start_time = time.time()
    while not buffer.endswith(TERM_CHAR):
        try:
            data = sock.recv(BUFFER_SIZE)
            if not data:
                # Connection closed by the peer
                raise ConnectionError("Connection closed by motor controller.")
            buffer += data
        except socket.timeout:
            raise TimeoutError("TCP recv timeout: no full message received.")
        
        # Check for timeout on the entire reception process
        if time.time() - start_time > sock.gettimeout():
            raise TimeoutError("TCP recv timeout on message reception.")
    return check_response(buffer).rstrip(TERM_CHAR).decode("ascii", errors="ignore")


def query_tcp_cmd(sock: socket.socket, cmd: str | bytes) -> bytes:
    """
    Sends a command and waits for a reply over an established TCP connection.
    """
    send_tcp_cmd(sock, cmd, verbose=False)
    return _recv_tcp_resp(sock)

