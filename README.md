# Bead-pull / bead-drop notes

This note is just a collection of my thoughts and ramblings on the hardware control for the bead-pull experiment. It includes personal notes and experiences and isn’t meant to serve as formal documentation.

## Notes on the experimental setup
The experimental setup is shown below. The stepper motor is connected to the bead via a fishing line, pulling/dropping the bead through the cavity. The PNA measures the S11 (i.e., frequency shift) of the cavity as a function of the bead position.
![alt text](media/exp_setup.png)

### List of hardware and communication methods
- PNA: Agilent N5230C (communication via ethernet cable, SCPI commands)
   - Notes here: didn't use GPIB for its redundancy on the driver installation on ANL laptop.
- Stepper motor driver: STAC5-IP-N120 (communication via ethernet cable, TCP port 7776, SCPI commands)
- Stepper motor: NEMA 23 (series 4412)

#### PNA setup
- Regarding on the controlling of the PNA, I used the PyVISA package to communicate with the PNA via SCPI commands. 
- Network configuration:
  - Laptop set to DHCP (automatic IP assignment; static IP is also fine, but I didn't want to deal with it)
  - On the PNA, find the IP in the `Utility/System/Configure/LAN Status` menu of the PNA. See below.
  ![alt text](media/IMG_5394.jpg)
  - Copy the listed IP address (e.g., 169.254.9.115) to the program to connect to the PNA. Run the cell in the script, and it should return the following:
      ```
      IDN: Agilent Technologies,N5230C,MY48100395,A.09.33.09
      Connection successful.
      ```

#### Stepper motor and driver setup
- If it is the first time connecting the stepper motor to the drive. You need to download the the STAC5-IP-N120 configuration software from the manufacturer's website. (Note, this software only works on Windows OS.) Check the specs of the motor, and configure the driver accordingly (e.g., current, torque etc). Otherwise, the motor may overheat with too much current. 
![alt text](media/drive_setup.png)
- Make sure you wire the motor and drive correctly based on the specifications. The motor used here is a 4-wire bipolar stepper motor, with encoders. I only used the 4 wires for the stepper motor. The encoder wires are not connected. 
- Network configuration:
  - STAC5-IP-N120 comes with a 16-position rotary switch for setting the IP address. Check the rotary switch position. Here I set the position to 0, with the IP address of `10.10.10.10`. 
  - For the laptop, set a static IP address of `10.10.10.11`, with the subnet mask `255.255.0.0`. 
  - Given the IP address (`10.10.10.10`), and the port number (`7776`), you can connect to the driver via TCP socket. (Note: if using UDP port, the port number is `7775`.).
  - Run the cell in the program, and it should return the following:
      ```
      Connecting to motor at 10.10.10.10:7776...
      Connection successful.
      Sending TCP command: 'ME' 
      ```

## Notes on real measurements

The program is written for the bead-drop on a standing wave cavity. SW cavity is relatively easy, where we only need to drop/pull the bead from the top/bottom of the cavity and record the frequency (i.e., S11). The field profile can be calculated from the frequency shift, where `E∝sqrt(Δf)=sqrt(f(z)-f0)`. 

Following are key steps for the measurement:
1. (Do this step manually) In the PNA, set the number of pts, frequency range (start, stop) and continuous mode (make the refreshing fast). Then calibrate the PNA with proper kit. Save the calibration file.
2. Connect both PNA and stepper motor driver to the laptop. Make sure the network configuration is correct. Run the cells in the program to connect to both devices.
3. Load all PNA calibration files in the program. Select and load the calibration file by GUI in the program.
4. Set the stepper motor parameters. The motor + drive used in this test is pretty powerful and referring to the manual, we can change its speed, acceleration, deceleration etc. However, from my experience, in this bead-drop application, those parameters don't affect the measurement much. The most important parameter is the scan step size, which determines the spatial resolution of the measurement. After calibrating the bead travel distance (e.g., 10000 ct per 30 mm), I used a step size of ~2 mm (i.e., 667 ct) for the L-band cavity.
5. Launch the scan, which simply wrapped in a for loop. The program will move the motor step by step, and at each step, trigger the PNA to take multiple measurements (i.e., S11) for statistics. The data is saved in a csv file.

