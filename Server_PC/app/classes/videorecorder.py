import cv2
import datetime
import os
import threading
from . import functions as fn
import time
import socket

class VideoRecorder:
    """This class implements a video recorder object.
    It is used to record time-lapse videos from the camera stream.
    It also handles the creation of thumbnails and the storage of the videos in the filesystem.
    """
    
    def __init__(self, cameraName, processName=""):
        self.cameraName = cameraName
        self.processName = processName
        self.cameraConfig = fn.read_config(cameraName)[0]
        self.date = None
        self.iniTicks = None
        self.videofilename = "DEFAULT.WEBM"
        self.thumbnailname = "DEFAULT.PNG"
        self.video_out = None

        self.tempfilename = ""
        self.recording = False
        
        #Get the path to the database file
        thisfolder = os.path.dirname(os.path.abspath(__file__))
        self.destfolder = os.path.join(thisfolder, '..', 'recordings')
        self.url = f"http://{self.cameraConfig['ip_address']}:{self.cameraConfig['port']}"

    
    def _recordTimeLapseWEBM(self, url, timespan):
        """
        Records a time-lapse from an MJPEG stream using OpenCV.
        Frames are stored as AVI (MJPG) to ensure compatibility,
        then transcoded to WebM using FFmpeg to obtain a clean,
        correctly-timed final video.
        """

        self.url = url

        # Open camera stream
        cap = cv2.VideoCapture(f"{self.url}{self.cameraConfig['path']}")
        if not cap.isOpened():
            print("Error opening camera.")
            return

        width, height = 320, 240

        # MJPG for AVI (works in all OpenCV builds)
        avi_fourcc = cv2.VideoWriter_fourcc(*'MJPG')

        # Filenames
        timestamp = datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')
        avi_file = f"{self.processName}{self.cameraName}_{timestamp}.avi"
        self.videofilename = avi_file.replace(".avi", ".webm")
        self.thumbnailname = self.videofilename.replace(".webm", ".jpg")

        # Temporary AVI recording (dummy fps)
        avi_writer = cv2.VideoWriter(
            avi_file,
            avi_fourcc,
            12.0,
            (width, height)
        )

        start_time = time.monotonic()
        frame_count = 0

        # Recording loop (real-time based)
        while self.recording:
            ret, frame = cap.read()
            if not ret:
                print("Error capturing frame.")
                break

            # Overlays
            frame = fn.add_datetime(frame)
            frame = fn.add_text(frame, self.cameraName, 10, 20)

            avi_writer.write(frame)
            frame_count += 1

            if time.monotonic() - start_time >= timespan:
                break

        # Release camera + AVI writer
        cap.release()
        avi_writer.release()

        # Measure real timing
        real_duration = time.monotonic() - start_time
        real_fps = frame_count / real_duration

        print(f"Recording finished:")
        print(f"  Frames captured : {frame_count}")
        print(f"  Real duration   : {real_duration:.2f}s")
        print(f"  Real FPS        : {real_fps:.2f}")

        # -------------------------
        # AVI → WebM (corrected FPS)
        # -------------------------
        # libvpx for VP8 (compatible everywhere)
        cmd = (
            f"ffmpeg -y -loglevel error "
            f"-i {avi_file} "
            f"-c:v libvpx -b:v 1M -r {real_fps:.3f} "
            f"{self.videofilename}"
        )
        os.system(cmd)

        # Remove temporary AVI
        os.remove(avi_file)

        # Create thumbnail from final WebM
        self.createThumbnail(self.videofilename, self.thumbnailname)

        # Move final files
        os.rename(self.videofilename, os.path.join(self.destfolder, self.videofilename))
        os.rename(self.thumbnailname, os.path.join(self.destfolder, self.thumbnailname))

        self.recording = False



    def recordTimeLapse(self,timespan):
        '''This method records a time-lapse video from the camera stream.
        It triggers a thread with the _recordTimeLapseWEBM method.
        
        Args:
            timespan (int): The duration of the video in seconds.
            
        Returns:
            None. It will start a recorder thread with the provided timespan.'''
        
        if self.recording==True:
            print("Busy recording")
            return
        print(f"Recording {self.cameraName}, {timespan} seconds")
        self.recording = True
        thread = threading.Thread(target=self._recordTimeLapseWEBM, args=(self.url,timespan,))
        thread.start()



    def recordProcessedTimeLapse(self,timespan):
        '''This method records a time-lapse video from the processed camera stream.
        It triggers a thread with the _recordTimeLapseWEBM method but using the processed stream instead of the raw stream.
        
        Args:
            timespan (int): The duration of the video in seconds.
            
        Returns:
            None. It will start a recorder thread with the provided timespan.'''

        if self.recording:
            print("Busy recording")
            return
        print(f"Recording {self.cameraName}, {timespan} seconds")
        self.recording = True

        host_name = socket.gethostname()+".local" #.local is needed to avoid having 127.0.0.1 as address (not used)
        #host_name = socket.getfqdn()
        server_ip = socket.gethostbyname(host_name)
        #This is the LOCAL result of the processed video (the one with the bounding boxes)
        processedurl = f"http://{server_ip}:{self.cameraConfig['mirrorport']}"
        print(processedurl)
        thread = threading.Thread(target=self._recordTimeLapseWEBM, args=(processedurl,timespan,))
        thread.start()




    def isRecording(self):
        '''Returns the recording status.'''
        return self.recording
    



    def stopRecording(self):
        '''Stops the recording loop.'''

        #This will break the recording loop
        self.recording = False
        print("Stopping recording")




    def startRecording(self):
        '''Just record a very long video until stopRecording is called'''
        self.recordTimeLapse(1000000)




    def createThumbnail(self, src, dest_file):
        '''Creates a thumbnail from a video file.
        Args:
            src (str): The source video file.
            dest_file (str): The destination thumbnail file.
        Returns:
            None. It will save the thumbnail in the filesystem.'''
        
        cap = cv2.VideoCapture(src)
        success, image = cap.read()
        if success:
            cv2.imwrite(dest_file, image)
        cap.release()



    def getLastThumbnailName(self):
        '''Returns the last thumbnail created'''
        return self.thumbnailname
    



    def getLastVideoName(self):
        '''Returns the last video created'''
        return self.videofilename
    


    def getLastThumbnailPath(self):
        '''Absolute path to the last thumbnail (to prevent the '..' in the path)'''
        return os.path.abspath(os.path.join(self.destfolder,self.thumbnailname))
    