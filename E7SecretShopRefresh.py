#import built-in
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import ImageTk, Image
import csv
import os
import time
import threading
from datetime import datetime
import re

#Library
import platform
import subprocess
import sys
import pyautogui
import cv2
import numpy as np
from PIL import ImageGrab
import random

IS_MAC = platform.system() == 'Darwin'
IS_WIN = platform.system() == 'Windows'

if IS_WIN:
    import pygetwindow as gw
    import keyboard
elif IS_MAC:
    try:
        import Quartz
    except ImportError:
        Quartz = None

    _esc_pressed = False

    class keyboard:
        @staticmethod
        def is_pressed(key):
            global _esc_pressed
            if key == 'esc':
                if Quartz is None:
                    return _esc_pressed
                return Quartz.CGEventSourceKeyState(
                    Quartz.kCGEventSourceStateCombinedSessionState,
                    53
                )
            return False

    def set_esc_pressed(val: bool):
        global _esc_pressed
        _esc_pressed = val

    class MacWindow:
        def __init__(self, title, pid, bounds):
            self.title = title
            self.pid = pid
            self._left = int(bounds.get('X', 0))
            self._top = int(bounds.get('Y', 0))
            self._width = int(bounds.get('Width', 906))
            self._height = int(bounds.get('Height', 539))

        @property
        def left(self):
            return self._left

        @property
        def top(self):
            return self._top

        @property
        def width(self):
            return self._width

        @property
        def height(self):
            return self._height

        @property
        def isMaximized(self):
            return False

        @property
        def isMinimized(self):
            return False

        def activate(self):
            script = f'tell application "{self.title}" to activate'
            subprocess.run(['osascript', '-e', script], capture_output=True)
            time.sleep(0.3)
            self._refresh_bounds()

        def restore(self):
            self.activate()

        def moveTo(self, x, y):
            script = f'''
            tell application "System Events"
                tell (first process whose unix id is {self.pid})
                    set position of window 1 to {{{x}, {y}}}
                end tell
            end tell'''
            subprocess.run(['osascript', '-e', script], capture_output=True)
            self._left, self._top = x, y

        def resizeTo(self, w, h):
            script = f'''
            tell application "System Events"
                tell (first process whose unix id is {self.pid})
                    set size of window 1 to {{{w}, {h}}}
                end tell
            end tell'''
            subprocess.run(['osascript', '-e', script], capture_output=True)
            self._width, self._height = w, h

        def _refresh_bounds(self):
            wins = _mac_get_windows_with_title(self.title)
            if wins:
                self._left = wins[0].left
                self._top = wins[0].top
                self._width = wins[0].width
                self._height = wins[0].height

    def _mac_get_windows_with_title(title: str):
        results = []
        if Quartz is None:
            return results
        window_list = Quartz.CGWindowListCopyWindowInfo(
            Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements,
            Quartz.kCGNullWindowID
        )
        for win in window_list:
            win_title = win.get('kCGWindowName', '')
            win_owner = win.get('kCGWindowOwnerName', '')
            pid = win.get('kCGWindowOwnerPID', 0)
            bounds = win.get('kCGWindowBounds', {})
            if win_title == title or win_owner == title:
                results.append(MacWindow(win_title or win_owner, pid, bounds))
        return results

    class gw:
        @staticmethod
        def getWindowsWithTitle(title):
            return _mac_get_windows_with_title(title)

        @staticmethod
        def getAllTitles():
            titles = set()
            if Quartz is None:
                return []
            window_list = Quartz.CGWindowListCopyWindowInfo(
                Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements,
                Quartz.kCGNullWindowID
            )
            for win in window_list:
                t = win.get('kCGWindowName', '')
                o = win.get('kCGWindowOwnerName', '')
                if t:
                    titles.add(t)
                if o:
                    titles.add(o)
            return list(titles)

else:
    try:
        import pygetwindow as gw
        import keyboard
    except ImportError:
        gw = None
        class keyboard:
            @staticmethod
            def is_pressed(key):
                return False

class ShopItem:
    def __init__(self, path='', image=None, price=0, count=0):
        self.path=path
        self.image=image
        self.price=price
        self.count=count

    def __repr__(self):
        return f'ShopItem(path={self.path}, image={self.image}, price={self.price}, count={self.count})'

class RefreshStatistic:
    def __init__(self):
        self.refresh_count = 0
        self.items = {}
        self.start_time = datetime.now()
        
    def updateTime(self):
        self.start_time = datetime.now()

    def addShopItem(self, path: str, name='', price=0, count=0):
        #load image using cv2, need to convert from BGR to RGB
        image = cv2.imread(os.path.join('assets', path))
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        newItem = ShopItem(path, image, price, count)
        self.items[name] = newItem
    
    def getInventory(self):
        return self.items

    def getName(self):
        return list(self.items.keys())

    def getPath(self):
        return [shop_item.path for shop_item in self.items.values()]
    
    def getItemCount(self):
        return [shop_item.count for shop_item in self.items.values()]
    
    def getTotalCost(self):
        total = 0
        for shop_item in self.items.values():
            total += shop_item.price * shop_item.count
        return total
    
    def incrementRefreshCount(self):
        self.refresh_count += 1
    
    def writeToCSV(self):
        res_folder = 'ShopRefreshHistory'
        if not os.path.exists(res_folder):
            os.makedirs(res_folder)

        gen_path = 'refreshAttempt'
        for name in self.getName():
            gen_path += name[:4]
        gen_path += '.csv'

        path = os.path.join(res_folder, gen_path)

        if not os.path.isfile(path):
            with open(path, 'w', newline='') as file:
                writer = csv.writer(file)
                column_name = ['Time', 'Duration', 'Refresh count', 'Skystone spent', 'Gold spent']
                column_name.extend(self.getName())
                writer.writerow(column_name)
        with open(path, 'a', newline='') as file:
            writer = csv.writer(file)
            data = [self.start_time, datetime.now()-self.start_time, self.refresh_count, self.refresh_count*3, self.getTotalCost()]
            data.extend(self.getItemCount())
            writer.writerow(data)

class SecretShopRefresh:
    def __init__(self, title_name: str, callback = None, tk_instance: tk = None, budget: int = None, allow_move: bool = False, debug: bool = False, join_thread: bool = False):
        #init state
        self.debug = debug
        self.loop_active = False
        self.loop_finish = True
        self.mouse_sleep = 0.3
        self.screenshot_sleep = 0.3
        self.callback = callback if callback else self.refreshFinishCallback
        self.budget = budget
        self.allow_move = allow_move
        self.join_thread = join_thread

        self.loading_asset = cv2.imread(os.path.join('assets', 'loading.jpg'))
        self.loading_asset= cv2.cvtColor(self.loading_asset, cv2.COLOR_BGR2GRAY)

        #find window
        self.title_name = title_name
        windows = gw.getWindowsWithTitle(self.title_name)
        self.window = next((w for w in windows if w.title == self.title_name), None)

        self.tk_instance = tk_instance
        self.rs_instance = RefreshStatistic()

        if IS_MAC and self.tk_instance:
            set_esc_pressed(False)
            self.tk_instance.bind_all('<Escape>', lambda e: set_esc_pressed(True))

    #Start shop refresh macro
    def start(self):
        if IS_MAC:
            set_esc_pressed(False)
        if self.loop_active or not self.loop_finish:
            return
        
        self.loop_active = True
        self.loop_finish = False 
        keyboard_thread = threading.Thread(target=self.checkKeyPress)
        refresh_thread = threading.Thread(target=self.shopRefreshLoop)
        keyboard_thread.daemon = True
        refresh_thread.daemon = True
        keyboard_thread.start()
        refresh_thread.start()
        if self.join_thread:
            keyboard_thread.join()
            refresh_thread.join()

    #Threads
    def checkKeyPress(self):
        while self.loop_active and not self.loop_finish:
            self.loop_active = not keyboard.is_pressed('esc')
            time.sleep(0.1)
        self.loop_active = False
        print('Terminating shop refresh ...')

    def refreshFinishCallback(self):
        print('Terminated!')

    def shopRefreshLoop(self):
        
        # Moving/resizing an elevated game window fails with "Access is denied" (error 5)
        # from a non-elevated process; continue with the window's current size instead.
        try:
            if self.window.isMaximized or self.window.isMinimized:
                self.window.restore()
        except Exception as e:
            print(f'[window] restore failed: {e}')
        try:
            if not self.allow_move: self.window.moveTo(0, 0)
            self.window.resizeTo(906, 539)
        except Exception as e:
            print(f'[window] could not move/resize window ({e}). Continuing with its current position/size; '
                  'please set the game window to 906x539 manually.')

        #show mini display
        #generating mini image
        mini_images = []
        hint, mini_labels = None, None
        if self.tk_instance:
            selected_path = self.rs_instance.getPath()
            for path in selected_path:
                img = Image.open(os.path.join('assets', path))
                img = img.resize((45,45))
                img = ImageTk.PhotoImage(img)
                mini_images.append(img)
            hint, mini_labels = self.showMiniDisplays(mini_images)

        #update state on minidisplay
        def updateMiniDisplay():
            for label, count in zip(mini_labels, self.rs_instance.getItemCount()):
                label.config(text=count)
            
        time.sleep(self.mouse_sleep)
        
        if not self.loop_active:
            if hint: hint.destroy()
            self.loop_finish = True
            self.callback()
            return
        
        try:
            #replace with window activate in python
            # window.minimize()
            # window.maximize()
            # window.restore()
            try:
                self.window.activate()
            except Exception as e:
                print(e)
            
            self.rs_instance.updateTime()
            self.clickShop()
            time.sleep(1)
            
            #item sliding const
            sliding_time = max(0.7+self.screenshot_sleep, 1)

            #Loop through shop 
            while self.loop_active:
                
                try:
                    self.window.resizeTo(906, 539)
                except Exception:
                    pass
                
                # screenshot = self.takeScreenshot()
                # ss = cv2.cvtColor(screenshot, cv2.COLOR_BGR2RGB)
                # cv2.imwrite('screenshot.png',ss)
                # input('wait')

                #array for determining if an item has been purchsed in this loop
                brought = set()
                if not self.loop_active: break

                #take screenshot, check for items, buy all items that appear
                time.sleep(sliding_time)    #This is a constant sleep to account for the item sliding in frame
                
                ###start of bundle refresh
                screenshot = self.takeScreenshot()
                #process_screenshot = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
                process_screenshot = screenshot

                #show processed image
                # cv2.imshow('Press any key to continue ...', process_screenshot)
                # cv2.waitKey(0)
                # cv2.destroyAllWindows()
                    
                # #checks if loading screen is blocking - No longer works cause loading symbol changed
                # check_screen, reset = self.checkLoading(process_screenshot)
                # if check_screen is None:
                #     break      
                # else:
                #     process_screenshot = check_screen

                # if reset:
                #     self.scrollUp()
                #     time.sleep(0.5)
                #     continue
                
                #loop through all the assets to find item to buy
                for key, shop_item in self.rs_instance.getInventory().items():
                    pos = self.findItemPosition(process_screenshot, shop_item.image)
                    if pos is not None:
                        self.clickBuy(pos)
                        shop_item.count += 1
                        brought.add(key)

                #real time count UI update
                if hint: updateMiniDisplay()
                if not self.loop_active: break
                
                #scroll shop
                self.scrollShop()
                time.sleep(max(0.3, self.screenshot_sleep))
                if not self.loop_active: break

                ###start of bundle refresh
                screenshot = self.takeScreenshot()
                #process_screenshot = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
                process_screenshot = screenshot

                #show processed image
                # cv2.imshow('Press any key to continue ...', process_screenshot)
                # cv2.waitKey(0)
                # cv2.destroyAllWindows()

                # #checks if loading screen is blocking  - no longer works cause loading changed
                # check_screen, reset = self.checkLoading(process_screenshot)
                # if check_screen is None:
                #     break      
                # else:
                #     process_screenshot = check_screen

                # if reset:
                #     for key in brought:
                #         value = self.rs_instance.getInventory().get(key)
                #         if value:
                #             value.count -= 1
                #     self.scrollUp()
                #     time.sleep(0.5)
                #     continue
                
                #loop through all the assets to find item to buy
                for key, shop_item in self.rs_instance.getInventory().items():
                    if key in brought:
                        continue
                    pos = self.findItemPosition(process_screenshot, shop_item.image)
                    if pos is not None:
                        self.clickBuy(pos)
                        shop_item.count += 1

                if hint: updateMiniDisplay()
                if not self.loop_active: break
                
                #check budget
                if self.budget:
                    if self.rs_instance.refresh_count >= self.budget // 3:
                        break
                    
                #refresh shop
                self.clickRefresh()
                self.rs_instance.incrementRefreshCount()
                time.sleep(self.mouse_sleep)
                if self.window.title != self.title_name: break

        except Exception as e:
            print(e)
            if hint: hint.destroy()
            self.rs_instance.writeToCSV()
            self.loop_active = False
            self.loop_finish = True
            self.callback()
            return
            
        if hint: hint.destroy()
        self.rs_instance.writeToCSV()
        self.loop_active = False
        self.loop_finish = True
        self.callback()

    #show mini display
    def showMiniDisplays(self, mini_images):
        bg_color = '#171717'
        fg_color = '#dddddd'

        if self.tk_instance is None:
            return None, None
        #Display exit key
        hint = tk.Toplevel(self.tk_instance)
        hint.geometry(r'200x200+%d+%d' % (self.window.left, self.window.top+self.window.height))
        hint.title('Hint')
        icon_path_png = os.path.join('assets', 'icon.png')
        icon_path_ico = os.path.join('assets', 'icon.ico')
        if IS_MAC and os.path.exists(icon_path_png):
            try:
                icon_img = tk.PhotoImage(file=icon_path_png)
                hint.iconphoto(False, icon_img)
            except Exception:
                pass
        elif os.path.exists(icon_path_ico):
            try:
                hint.iconbitmap(icon_path_ico)
            except Exception:
                pass
        tk.Label(master=hint, text='Press ESC to stop refreshing!', bg=bg_color, fg=fg_color).pack()
        hint.config(bg=bg_color)

        #Display stat
        mini_stats = tk.Frame(master=hint, bg=bg_color)
        mini_labels = []
        
        #packing mini image
        for img in mini_images:
            frame = tk.Frame(mini_stats, bg=bg_color)
            tk.Label(master=frame, image=img, bg=bg_color).pack(side=tk.LEFT)
            count = tk.Label(master=frame, text='0', bg=bg_color, fg='#FFBF00')
            count.pack(side=tk.RIGHT)
            mini_labels.append(count)
            frame.pack()
        mini_stats.pack()
        return hint, mini_labels

    #add item to list
    def addShopItem(self, path: str, name='', price=0, count=0):
        self.rs_instance.addShopItem(path, name, price, count)

    def _print_screenshot_permission_hint(self):
        print('[screenshot] macOS screen capture failed. This usually means Screen Recording permission is not enabled for the app running this script (Terminal, VS Code, or Python).')
        print('[screenshot] Go to System Settings > Privacy & Security > Screen Recording and enable the app you are using to run this script.')

    #take screenshot of entire window
    def takeScreenshot(self):
        try:
            try:
                self.window.activate()
            except Exception as e:
                print(e)

            left = int(self.window.left)
            top = int(self.window.top)
            width = int(self.window.width)
            height = int(self.window.height)
            bbox = None

            if self.debug:
                print(f'[screenshot] window rect: left={left}, top={top}, width={width}, height={height}')

            if width > 0 and height > 0:
                screen_width, screen_height = pyautogui.size()
                screen_width = max(1, int(screen_width))
                screen_height = max(1, int(screen_height))

                left = max(0, min(int(left), screen_width - 1))
                top = max(0, min(int(top), screen_height - 1))
                width = max(1, min(int(width), screen_width - left))
                height = max(1, min(int(height), screen_height - top))
                right = left + width
                bottom = top + height

                if self.debug:
                    print(f'[screenshot] final rect: left={left}, top={top}, right={right}, bottom={bottom}, screen={screen_width}x{screen_height}')

                if left < 0 or top < 0 or right > screen_width or bottom > screen_height:
                    print(f'Window rect out of bounds: {left},{top},{right},{bottom} screen={screen_width}x{screen_height}. Using full-screen capture.')
                else:
                    bbox = (left, top, right, bottom)
            else:
                print(f'Invalid window size: {width}x{height}. Using full-screen capture.')

            use_bbox = bbox is not None and len(bbox) == 4 and bbox[2] > bbox[0] and bbox[3] > bbox[1]
            if not use_bbox and self.debug:
                print('[screenshot] rectangle is invalid, using full-screen capture instead')

            screenshot = None
            try:
                if use_bbox:
                    screenshot = ImageGrab.grab(bbox=bbox)
                else:
                    screenshot = ImageGrab.grab()
            except Exception as e:
                if 'rect' in str(e).lower() or 'create image' in str(e).lower() or 'cannot identify image file' in str(e).lower():
                    print(f'ImageGrab rect error: {e}. Falling back to full-screen capture.')
                    self._print_screenshot_permission_hint()
                else:
                    print(f'ImageGrab failed: {e}. Trying pyautogui fallback...')
                try:
                    if use_bbox:
                        screenshot = pyautogui.screenshot(region=(left, top, width, height))
                    else:
                        screenshot = pyautogui.screenshot()
                except Exception as e2:
                    print(f'pyautogui screenshot failed: {e2}')
                    self._print_screenshot_permission_hint()
                    screenshot = None

            if screenshot is None and IS_MAC:
                screenshot = self._mac_screencapture(bbox if use_bbox else None)

            if screenshot is None:
                if self.debug:
                    print('[screenshot] no image captured; check the rectangle values above')
                return None

            if self.debug:
                debug_dir = os.path.join('debug')
                os.makedirs(debug_dir, exist_ok=True)
                debug_path = os.path.join(debug_dir, f'screenshot_{int(time.time())}.png')
                if hasattr(screenshot, 'save'):
                    screenshot.save(debug_path)
                else:
                    Image.fromarray(screenshot).save(debug_path)
                print(f'[screenshot] saved image to {debug_path}')

            screenshot = screenshot.convert('RGB')
            screenshot = np.array(screenshot)
            return screenshot

        except Exception as e:
            print(e)
            return None

    def _mac_screencapture(self, bbox):
        try:
            import tempfile
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                temp_path = tmp.name

            cmd = ['screencapture', '-x']
            if bbox is not None:
                left, top, right, bottom = bbox
                if right > left and bottom > top:
                    cmd += ['-R', f'{left},{top},{right-left},{bottom-top}']
                else:
                    if self.debug:
                        print('[screenshot] macOS rect invalid, retrying full-screen capture')
                    bbox = None
            if self.debug:
                print(f'[screenshot] macOS cmd: {cmd}')
            cmd.append(temp_path)

            completed = subprocess.run(cmd, capture_output=True)
            if completed.returncode != 0 and bbox is not None:
                print('screencapture command failed:', completed.stderr.decode(errors='ignore'))
                print('[screenshot] retrying macOS capture without rectangle')
                cmd = ['screencapture', '-x', temp_path]
                completed = subprocess.run(cmd, capture_output=True)
            if completed.returncode != 0:
                print('screencapture command failed:', completed.stderr.decode(errors='ignore'))
                self._print_screenshot_permission_hint()
                try:
                    os.unlink(temp_path)
                except Exception:
                    pass
                return None

            try:
                img = Image.open(temp_path)
                img.load()
            except Exception as e:
                print('screencapture open failed:', e)
                return None
            finally:
                try:
                    os.unlink(temp_path)
                except Exception:
                    pass

            return img
        except Exception as e:
            print('mac_screencapture exception:', e)
            return None
        
    def checkLoading(self, process_screenshot):
        result = cv2.matchTemplate(process_screenshot, self.loading_asset, cv2.TM_CCOEFF_NORMED)
        loc = np.where(result >= 0.75)
        if loc[0].size <= 0:
            return process_screenshot, False
        
        for _ in range(14):
            time.sleep(1)
            screenshot = self.takeScreenshot()
            if screenshot is None:
                return process_screenshot, False
            process_screenshot = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
            result = cv2.matchTemplate(process_screenshot, self.loading_asset, cv2.TM_CCOEFF_NORMED)
            loc = np.where(result >= 0.75)
            if loc[0].size <= 0:
                time.sleep(1.5)
                screenshot = self.takeScreenshot()
                if screenshot is None:
                    return process_screenshot, False
                process_screenshot = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
                return process_screenshot, True

        return None, False

    #return item position
    def findItemPosition(self, process_screenshot, process_item):
        if process_screenshot is None or process_item is None:
            return None

        if process_screenshot.size == 0 or process_item.size == 0:
            if self.debug:
                print('[match] empty screenshot or template received')
            return None

        #reduce noise
        try:
            process_screenshot = cv2.GaussianBlur(process_screenshot, (3, 3), 0)
            process_item = cv2.GaussianBlur(process_item, (3, 3), 0)
        except cv2.error as e:
            if self.debug:
                print(f'[match] blur failed: {e}')
            return None

        try:
            result = cv2.matchTemplate(process_screenshot, process_item, cv2.TM_CCOEFF_NORMED)
        except cv2.error as e:
            print('template match error:', e)
            return None

        loc = np.where(result >= 0.70)
        x, y = 1, 1
        #print(len(loc[0]))

        #debug mode!
        if self.debug and loc[0].size > 0:
            print('Number of template found: ' + str(loc[0].size))
            debug_screenshot = process_screenshot.copy()
            #debug_screenshot = cv2.cvtColor(debug_screenshot, cv2.COLOR_GRAY2RGB)
            
            #create heatmap
            result_norm = cv2.normalize(result, None, 0, 1, cv2.NORM_MINMAX)
            result_uint8 = np.uint8(result_norm * 255)
            heatmap = cv2.applyColorMap(result_uint8, cv2.COLORMAP_JET)

            #show all on screen
            for pt in zip (*loc[::-1]):
                cv2.rectangle(debug_screenshot, pt, (pt[0] + process_item.shape[1], pt[1] + process_item.shape[0]), (0, 255, 0), 1)
            
            cv2.imshow('Press any key to continue ...', debug_screenshot)
            cv2.imshow('Heatmap', heatmap)
            #cv2.imwrite('Debug.png', debug_screenshot)
            cv2.waitKey(0)
            cv2.destroyAllWindows()
            time.sleep(1)
            self.window.activate()
            time.sleep(1)
        
        if loc[0].size > 0:
            x = self.window.left + self.window.width*0.90
            y = self.window.top + loc[0][0] + self.window.height*0.085
            pos = (x, y)
            return pos

        if self.debug:
            debug_dir = os.path.join('debug')
            os.makedirs(debug_dir, exist_ok=True)
            debug_path = os.path.join(debug_dir, f'no_match_{int(time.time())}.png')
            cv2.imwrite(debug_path, cv2.cvtColor(process_screenshot, cv2.COLOR_RGB2BGR))
            print(f'[match] template not found. Saved screenshot to {debug_path}')

        return None
    
    #BUY MACRO
    def clickBuy(self, pos):
        if pos is None:
            return False
        x, y = pos
        pyautogui.moveTo(x, y)
        pyautogui.click(clicks=2, interval=self.mouse_sleep)
        time.sleep(self.mouse_sleep)
        self.clickConfirmBuy()
        return True

    def clickConfirmBuy(self):
        x = self.window.left + self.window.width * 0.55
        y = self.window.top + self.window.height * 0.70
        pyautogui.moveTo(x, y)
        pyautogui.click(clicks=2, interval=self.mouse_sleep)
        time.sleep(self.mouse_sleep)
        time.sleep(self.screenshot_sleep)   #Account for Loading

        # #checks if loading screen is blocking
        # screenshot = self.takeScreenshot()
        # process_screenshot = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
        # self.checkLoading(process_screenshot)

    #REFRESH MACRO
    def clickRefresh(self):
        x = self.window.left + self.window.width * 0.20
        y = self.window.top + self.window.height * 0.90
        pyautogui.moveTo(x, y)
        pyautogui.click(clicks=2, interval=self.mouse_sleep)
        time.sleep(self.mouse_sleep)
        self.clickConfirmRefresh()

    def clickConfirmRefresh(self):
        x = self.window.left + self.window.width * 0.58
        y = self.window.top + self.window.height * 0.65
        pyautogui.moveTo(x, y)
        pyautogui.click(clicks=2, interval=self.mouse_sleep)
        time.sleep(self.screenshot_sleep)   #Account for Loading

    #SHOP MACRO
    def clickShop(self):
        #wake window
        x = self.window.left + self.window.width * 0.05
        y = self.window.top + self.window.height * 0.41
        pyautogui.moveTo(x, y)
        pyautogui.click()

        time.sleep(self.mouse_sleep)

        #old lobby
        x = self.window.left + self.window.width * 0.44
        y = self.window.top + self.window.height * 0.26
        pyautogui.moveTo(x, y)
        pyautogui.click()

        time.sleep(self.mouse_sleep)

        #new lobby
        x = self.window.left + self.window.width * 0.05
        y = self.window.top + self.window.height * 0.41
        pyautogui.moveTo(x, y)
        pyautogui.click()

    def scrollShop(self):
        x = self.window.left + self.window.width * 0.58
        y = self.window.top + self.window.height * 0.65
        pyautogui.moveTo(x, y)
        time.sleep(0.05)
        pyautogui.mouseDown(button='left')
        time.sleep(0.05)
        pyautogui.moveTo(x, y-self.window.height*0.277)
        time.sleep(0.05)
        pyautogui.mouseUp(button='left')
        time.sleep(0.05)
    
    def scrollUp(self):
        x = self.window.left + self.window.width * 0.58
        y = self.window.top + self.window.height * 0.65
        pyautogui.moveTo(x, y-self.window.height*0.277)
        time.sleep(0.1)
        pyautogui.mouseDown(button='left')
        time.sleep(0.1)
        pyautogui.moveTo(x, y)
        pyautogui.mouseUp(button='left')

class AppConfig():
    def __init__(self):
        # here is where you can config setting
        #general setting
        self.RECOGNIZE_TITLES = {'Epic Seven',
                                 'BlueStacks App Player',
                                 'LDPlayer',
                                 'MuMu Player 12',
                                 '에픽세븐',
                                 'Google Play Games on PC Emulator'}        #if detected title show up in the select bar so that you don't need to manual enter
        #list of all the purchasable item
        self.ALL_ITEMS = [['cov.png', 'Covenant bookmark', 184000],
                          ['mys.png', 'Mystic medal', 280000],
                          ['fb.png', 'Friendship bookmark', 18000]]
        self.MANDATORY_PATH = {'cov.png', 'mys.png'}        #make item unable to be unselected
        self.DEBUG = False
        

class AutoRefreshGUI:
    def __init__(self):
        self.app_config = AppConfig()
        self.root = tk.Tk()
        
        #gui
        #color
        self.unite_bg_color = '#171717'
        self.unite_text_color = '#dddddd'

        self.root.config(bg=self.unite_bg_color)
        #self.root.attributes("-alpha", 0.95)

        self.root.title('SHOP AUTO REFRESH')
        self.root.geometry('420x745')
        self.root.minsize(420, 745)
        icon_path_ico = os.path.join('assets', 'gui_icon.ico')
        icon_path_png = os.path.join('assets', 'gui_icon.png')
        if IS_MAC and os.path.exists(icon_path_png):
            try:
                icon_img = tk.PhotoImage(file=icon_path_png)
                self.root.iconphoto(False, icon_img)
            except Exception:
                pass
        elif os.path.exists(icon_path_ico):
            try:
                self.root.iconbitmap(icon_path_ico)
            except Exception:
                pass
        self.title_name = ''
        self.mouse_speed = 0.3
        self.screenshot_speed = 0.3
        self.ignore_path = {'fb.png'}
        self.keep_image_open = []
        self.lock_start_button = False
        self.budget = ''

        #app title and image        #apply ui change here
        app_title = tk.Label(self.root, text='Epic Seven shop refresh',
                             font=('Helvetica',24),
                             bg=self.unite_bg_color,
                             fg=self.unite_text_color)
        
        #title selection combo box
        def onSelect(event):
            t_name = titles_combo_box.get()
            if t_name not in gw.getAllTitles():
                self.start_button.config(state=tk.DISABLED)
                return
            
            self.title_name = titles_combo_box.get()
            if not self.lock_start_button:
                self.start_button.config(state=tk.NORMAL)

        def onEnter(event):
            title = titles_combo_box.get()
            if title == '' or title not in gw.getAllTitles():
                self.start_button.config(state=tk.DISABLED)
                return
            self.title_name = titles_combo_box.get()
            if not self.lock_start_button:
                self.start_button.config(state=tk.NORMAL)

        #sort title
        titles = [title for title in self.app_config.RECOGNIZE_TITLES]
        titles.sort()

        titles_combo_box = ttk.Combobox(master=self.root,
                                    values=titles)
        titles_combo_box.config()       #apply ui change here
        titles_combo_box.bind('<<ComboboxSelected>>', onSelect)
        titles_combo_box.bind('<KeyRelease>', onEnter)
        
        #special setting
        special_frame = tk.Frame(self.root, bg=self.unite_bg_color)
        self.hint_cbv = tk.BooleanVar(value=True)
        self.move_zerozero_cbv = tk.BooleanVar(value=True)
        # self.random_click_cbv = tk.BooleanVar(value=False)
        # self.debug_cbv = tk.BooleanVar(value=False)
        
        def setupSpecialSetting(label, value):
            frame = tk.Frame(special_frame, bg=self.unite_bg_color)
            special_label = tk.Label(master=frame,
                             text=label,
                             bg=self.unite_bg_color,
                             fg=self.unite_text_color,
                             font=('Helvetica',12))
            special_cb = tk.Checkbutton(master=frame,
                                font=('Helvetica',14),
                                variable=value,
                                bg=self.unite_bg_color)
            special_cb.select()
            special_label.pack(side=tk.LEFT)
            special_cb.pack(side=tk.RIGHT)
            frame.pack()

        setupSpecialSetting('Hint:', self.hint_cbv)
        setupSpecialSetting('Auto move emulator window to top left:', self.move_zerozero_cbv)
        
        # setupSpecialSetting('Random click offset:', self.random_click_cbv)
        # setupSpecialSetting('Check random click offset:', self.debug_cbv)

        #setting frame
        setting_frame = tk.Frame(self.root)
        setting_frame.config(bg=self.unite_bg_color)        #apply ui change here
        def packSettingEntry(text, default = None):
            frame = tk.Frame(setting_frame, bg=self.unite_bg_color, pady=4)
            label = tk.Label(master=frame,
                             text=text,
                             bg=self.unite_bg_color,
                             fg=self.unite_text_color,
                             font=('Helvetica',12))         #apply ui change here
            entry = tk.Entry(master=frame,
                             bg='#333333',
                             fg=self.unite_text_color,
                             font=('Helvetica',12),
                             width=10)
            label.pack(side=tk.LEFT)
            if default or default == 0:
                entry.insert(0, default)
            
            entry.pack(side=tk.RIGHT)
            frame.pack()
            return entry


        #start refreshing button
        self.start_button = tk.Button(master=self.root,
                                text='Start refresh',
                                font=('Helvetica',14),
                                state=tk.DISABLED,
                                command=self.startShopRefresh)
        google_play_title_pattern = re.compile(r"^(Epic Seven|에픽세븐) - \w+$", re.UNICODE)

        def detectWindow():
            current_titles = gw.getAllTitles()
            found = next((t for t in titles if t in current_titles), None)
            #check for google play title
            if not found:
                found = next((t for t in current_titles if google_play_title_pattern.fullmatch(t)), None)
            if found:
                self.title_name = found
                titles_combo_box.set(found)
                if not self.lock_start_button:
                    self.start_button.config(state=tk.NORMAL)
            return found

        def onRescan():
            if not detectWindow():
                self.start_button.config(state=tk.DISABLED)
                messagebox.showinfo('Not found', 'No game window found. Open the game and try again.')

        detectWindow()

        #UI from top to down
        app_title.pack(pady=(15,0))
        #Step 1 Select the emulator
        #Type in the window title of your emulator. For example, window title of this program is: SHOP AUTO REFRESH
        self.packMessage('Select emulator or type emulator\'s window title:')
        titles_combo_box.pack()
        tk.Button(master=self.root, text='Refresh window list', command=onRescan).pack(pady=(5,0))
        #Step 2 Select item
        self.packMessage('Select item that you are looking for:')
        for index, item in enumerate(self.app_config.ALL_ITEMS):
            self.keep_image_open.append(ImageTk.PhotoImage(Image.open(os.path.join('assets', item[0]))))
            self.packItem(index, item[0])
        self.packMessage('Setting:', 18, (10,0))
        #Step 3 Select setting
        #check if input is valid
        def validateFloat(value, action):
            if action == '1':
                try:
                    float_value = float(value)
                    return float_value >= 0 and float_value <= 10
                except:
                    return False
            return True
        
        def validateInt(value):
            try:
                if value == '':
                    return True
                int_value = int(value)
                if int_value > 100000000:
                    return False
                else:
                    return value.isdigit()
            except:
                return False
        
        valid_float_reg = self.root.register(validateFloat)
        self.mouse_speed_entry = packSettingEntry('Mouse speed (s):', self.mouse_speed)
        self.screenshot_speed_entry = packSettingEntry('Screenshot speed (s):', self.screenshot_speed)
        self.mouse_speed_entry.config(validate='key', validatecommand=(valid_float_reg, '%P', '%d'))
        self.screenshot_speed_entry.config(validate='key', validatecommand=(valid_float_reg, '%P', '%d'))

        valid_int_reg = self.root.register(validateInt)
        self.limit_spend_entry = packSettingEntry('How many skystone do you want to spend? :', None)
        self.limit_spend_entry.config(validate='key', validatecommand=(valid_int_reg, '%P'))

        #Step 3.5 special setting and setting
        special_frame.pack(pady=(0,5))
        setting_frame.pack()

        #Step 4 profit
        self.start_button.pack(pady=(30,0))
        
        self.root.mainloop()
        
    def packItem(self, index, path):        #change ui here

        def updateIgnore():
            if cbv.get() == 1:
                self.ignore_path.discard(path)
            else:
                self.ignore_path.add(path)
        
        cbv = tk.IntVar()
        frame = tk.Frame(self.root, bg=self.unite_bg_color, pady=10)
        cb = tk.Checkbutton(master=frame, variable=cbv, command=updateIgnore, bg=self.unite_bg_color)
        cb.pack(side=tk.LEFT)
        
        if path in self.app_config.MANDATORY_PATH:
            cb.config(state=tk.DISABLED)
            cb.select()
        
        image_label = tk.Label(master=frame, image=self.keep_image_open[index], bg='#FFBF00')
        image_label.pack(side=tk.RIGHT)
        frame.pack()

    def packMessage(self, message, text_size=14, pady=10):               #apply ui change here
        new_label = tk.Label(self.root, text=message, font=('Helvetica',text_size), bg=self.unite_bg_color, fg=self.unite_text_color)
        new_label.pack(pady=pady)
        return new_label

    def refreshComplete(self):
        print('Terminated!')
        self.root.title('SHOP AUTO REFRESH')
        self.start_button.config(state=tk.NORMAL)
        self.lock_start_button = False

    #start refresh loop    
    def startShopRefresh(self):
        self.root.title('Press ESC to stop!')
        self.lock_start_button = True
        self.start_button.config(state=tk.DISABLED)
        self.ssr = SecretShopRefresh(title_name=self.title_name, callback=self.refreshComplete, debug=self.app_config.DEBUG)

        if self.hint_cbv.get():
            self.ssr.tk_instance = self.root

        if not self.move_zerozero_cbv.get():
            self.ssr.allow_move = True

        #setting item to refresh for
        for item in self.app_config.ALL_ITEMS:
            if item[0] not in self.ignore_path:
                self.ssr.addShopItem(path=item[0], name=item[1], price=item[2])
        
        #setting mouse speed
        self.ssr.mouse_sleep = float(self.mouse_speed_entry.get()) if self.mouse_speed_entry.get() != '' else self.mouse_speed
        self.ssr.screenshot_sleep = float(self.screenshot_speed_entry.get()) if self.screenshot_speed_entry.get() != '' else self.screenshot_speed
        self.ssr.mouse_sleep = max(0.01, self.ssr.mouse_sleep)
        self.ssr.screenshot_sleep = max(0.01, self.ssr.screenshot_sleep)

        #setting up skystone budget
        if self.limit_spend_entry.get() != '':
            self.ssr.budget = int(self.limit_spend_entry.get())

        print('refresh shop start!')
        print('Budget:', self.ssr.budget)
        print('Mouse speed:', self.ssr.mouse_sleep)
        print('Screenshot speed', self.ssr.screenshot_sleep)
        if self.ssr.budget and self.ssr.budget >= 1000:
            ev_cost = 1691.04536 * int(self.ssr.budget) * 2
            ev_cov = 0.006602509 * int(self.ssr.budget) * 2
            ev_mys = 0.001700646 * int(self.ssr.budget) * 2
            print('Approximation based on budget:')
            print(f'Cost: {int(ev_cost):,}')
            print(f'Cov: {ev_cov}')
            print(f'mys: {ev_mys}')
        print()
        
        self.ssr.start()

def relaunchAsAdmin():
    # The game runs elevated on Windows; moving/resizing its window needs the same privilege.
    import ctypes
    try:
        if ctypes.windll.shell32.IsUserAnAdmin():
            return False
        params = ' '.join(f'"{a}"' for a in sys.argv)
        return ctypes.windll.shell32.ShellExecuteW(None, 'runas', sys.executable, params, None, 1) > 32
    except Exception as e:
        print(f'[admin] could not relaunch as administrator: {e}')
        return False

if __name__ == '__main__':
    if IS_WIN and relaunchAsAdmin():
        sys.exit(0)
    # Secret shop with GUI
    gui = AutoRefreshGUI()
    
    # # Uncomment below code start secret shop without gui, remember to comment "gui = AutoRefreshGUI()" above
    # # Here are some parameter that you can pass in to secret shop class
    # # title_name: str      name of your emulator window
    # # call_back: func      callback function when the macro terminates
    # # budget: int          the ammont of skystone that you want to spend
    # # debug: boolean       this will help you debug problem with the program
    # # join_thread: boolean        you have to join thread if nothing is blocking the main process from completing
    
    # if not os.path.isdir(os.path.join('assets')):
    #     print('\'assets\' folder is missing! Make sure you have the assets folder in the same directory')
    #     input('Press enter to exit ...')

    # else:
    #     print('Here are the active windows\n')
    #     for title in gw.getAllTitles():
    #         if title != '':
    #             print(title)
    #     print()
    #     win = input('Emulator\'s window name: ')
        
    #     if win in gw.getAllTitles() and win != '':
    #         try:
    #             budget = int(input('Amount of skystone that you want to spend: '))
    #         except:
    #             print('invalid input, default to 1000 skystone budget')
    #             budget = 1000

    #         ssr = SecretShopRefresh(title_name=win, budget=budget, join_thread=True)       #init macro instance with the application title being epic seven
    #         ssr.addShopItem('cov.jpg', 'Covenant bookmark', 184000)     #adding items to refresh, cov.jpg needs to be in: assets/cov.jpg
    #         ssr.addShopItem('mys.jpg', 'Mystic medal', 280000)
    #         #ssr.addShopItem('fb.jpg', 'Friendship bookmark', 18000)     #comment out this, if you don't need to test
    #         input('press Enter to start ...')
    #         print('press esc to stop shop refresh')
    #         ssr.start()     #Start macro instance, use ESC to terminate macro

    #     else:
    #         input('Wrong title, close program')    
    #     # Eric baby piles approved