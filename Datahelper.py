# -*- coding: utf-8 -*-
import sys
import os
import json
import base64
from pathlib import Path
from tempfile import NamedTemporaryFile

# ==================== 环境兼容 ====================
# 自动检测是否为完整包环境（内嵌Python）
_embedded_python_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "python-3.10.11-embed-amd64")
if os.path.isdir(_embedded_python_dir):
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    os.environ['QT_QPA_PLATFORM_PLUGIN_PATH'] = os.path.join(
        _embedded_python_dir, 'Lib', 'site-packages', 'PyQt5', 'Qt5', 'plugins'
    )

from PyQt5 import QtWidgets, QtCore, QtGui
from PyQt5.QtWidgets import (QApplication, QMainWindow, QFileDialog, QMessageBox, QProgressDialog,
                              QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
                              QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView, QCheckBox,
                              QWidget, QInputDialog)
from PyQt5.QtCore import QObject, QTimer, pyqtSignal, Qt

# 版本信息
__version__ = "0.3.3"
__repo__ = "Funny1Potato/FP-DataHelper"

# 导入更新模块
from updater import Updater, CheckThread, DownloadThread
from method_process import MethodProcess, PROGRAM_DIR, RETIRED_SORTER
from Methods.desktop_options import METHOD_PRESENTATION, MethodParameterForm, OavColumnsDialog, show_alignment_preview


# 图标 base64 数据 (64x64)
ICON_BASE64 = "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAAAXNSR0IArs4c6QAAAARnQU1BAACxjwv8YQUAAAAJcEhZcwAAEnQAABJ0Ad5mH3gAAAGHaVRYdFhNTDpjb20uYWRvYmUueG1wAAAAAAA8P3hwYWNrZXQgYmVnaW49J++7vycgaWQ9J1c1TTBNcENlaGlIenJlU3pOVGN6a2M5ZCc/Pg0KPHg6eG1wbWV0YSB4bWxuczp4PSJhZG9iZTpuczptZXRhLyI+PHJkZjpSREYgeG1sbnM6cmRmPSJodHRwOi8vd3d3LnczLm9yZy8xOTk5LzAyLzIyLXJkZi1zeW50YXgtbnMjIj48cmRmOkRlc2NyaXB0aW9uIHJkZjphYm91dD0idXVpZDpmYWY1YmRkNS1iYTNkLTExZGEtYWQzMS1kMzNkNzUxODJmMWIiIHhtbG5zOnRpZmY9Imh0dHA6Ly9ucy5hZG9iZS5jb20vdGlmZi8xLjAvIj48dGlmZjpPcmllbnRhdGlvbj4xPC90aWZmOk9yaWVudGF0aW9uPjwvcmRmOkRlc2NyaXB0aW9uPjwvcmRmOlJERj48L3g6eG1wbWV0YT4NCjw/eHBhY2tldCBlbmQ9J3cnPz4slJgLAAAcIklEQVR4Xs2bd5yVxfX/PzNPvf3uvXcbRXrvSBVEESnGGiUxGDVGzEuJ+rNhI5aYn1EsGEtEE6NEjTURUIx0AWmBBREWlt6WsuXeu3v7ferM74+7C7uXXQSJ39/3/Xo9r9fy3DNnZs6cmTnPmYHgR6Rz584+XdeLTNMMEUlSAQAWOGBlRVGsI4REjx49Wpdf7n8Skv/iHCHFxcUXM4tdCYoxnKA7OPG0Wg23swD2AVgDSlcTzjeGw+H9+WI/Jq207OwpLCy8loM+aZpW/4xmwLItAAAlhIEQxhgDIUTwupxEFAVwzgEAhJxsAufcArCbEmwA+KpwOPw+gJzgj8Q5GyAUCpUSIjyvm9aNqXQGndqXxC4Y3Fcb1KszikN+4nWoAiVUoAK1TYLs829+Imyp2NeGEAJN12HZNqeEMs45VRSZuBwqKKUg4LBt9hVj1g319fXx/Hr/W5yTAYLB4BAQcUEynSkpCvhif7j35sz1l41xOXweJ+GQwBngdICLonW4fHf8j7M/ZHPmLfVxDta1Q9v0qMG9zEE9u5A2pSFSV59kH321iqwpK3fbjLm8bickUQRjbDsl/MZwOLw1v/7/Bj/YAEVFRZ0Zx/q6eKro4qH9qj959XdyqKQowJMp6IYJQgiUAh8OHzwSmfb71+yFy1c7nG4vbrpmfOaGK8eS4X27O2Svy5EzFAcoBbeszLfbdidmf/Sl/a+FqzzprO4t8HnBOVIE9tRIJPJpfjvOlR9kgDZtPEHddKyLxlLdLx05oGrh2390i4Lo0ZIpAIDqcoB73Mbf350bufXRWVL7NiV0xh3XG9dPGqP6i0MeYlkiy2gwLavZBBcoheRygMuSeXDPodijL80x/7lwddDrcSmyJMA09DtjsdjsJkXOmbM2QO/eveXa2siK+mT6gmF9u1cve/dZ1elQ/dlUBgSA6nHhWFW4/tFZb2vzlqymT93za3Lfrdc5iCJ7kM5C0418ladAAChuJ7iqaO9/+GX0jidf9Ymi5FYVEcy2ropGowvyy/xQhPwX3w/5qD6ZmXTNJSOrF855xiULgi+bzgIAHH4v1paV1/S/4jdWcShAlr77vDJh/KggS2uKkcrCsu18Za1iGSagGeKg4QM8Q7p1jLz3xTIqUEGmlI7o1LHjG+Fw+MyVnYazMkAwWPh0Rrfu6NahTWTJO8+oIqXebCYLQghESUQyk03/+f3PD0/75ZXeF37/f/xeRXHr8SRhnDfzNc45HIoM0e2EKAogHGC2DTTZEhvlWFYjPfp1d/fp2Cb8yVerRFmSirLZVCqTya5tJvwDOeMpUFxc3Mm0+L5EKm2tendm9IJRg0uzdfET+7goiagO19UCENp1ah80Ygmwhr0+HyEnm9i0fW8MlCYuGNjTV9yupL0VT7XoJYQQyKEC9t7782umPvZyYYHXnSUE3cPhcHW+7Nlyxh6gOhz/N5HODp88cVTtvXdMCZmxZLOyzLYRKPC5vIECJwwDgihCoDnjnAh6GhZI6vdZC5as3ffB5ysymyv2Ojdv3yP5nQ4z4PdAlkSRc37KwBDdIIOG9JXWbtwa31dZUyAJgj+bzZzzWnBKRS3h8bQJipJ+SNMtefM/X4716tWlSEumT/yuOlRwVWZIZ7NV4YgVT2UkRRBYwO/lPp9HhMMhE0oFbjO7bPP2xPN/+zT9zeYKybZMRVUkqIpshQI+o3vHdulbrp0gXzS0/3mWpp/SNtXvxZJl66sn3f54KOj3CAR80LnGB6dU0hKhUNG98VT2T9deOqL6o9lPBs14SmKcgxICye/hlQePRF979zPjq9WblMrqatk0bEUghLncDqNtcaE5vE8Pa+zowWzbrgOZY9X1vFfXDt5Rg3oL3TuUUp/bJSiyJDDOlGzWIIwxyLIotBQAi6IAUJo+/7q7tQNHqoKqLH4diUTG5cudDWdkgEAwtC2RzvZd+feZtaNGDCzOJlIQKIHk81rvf/R5ze1PvuzWsroPQs7tbdNsUpo0hvM2oTT1wkO/id1/39QAEQQPojHYNsstdpyBgDT83ULvG1AKfPxPsz+ofuC5t0oKQwHCbPPqaDT6Rb7cmfK9BggGg0OyhlU2qGfXutUfvajauuG0bAYl4GPv/2Ne1a8eeSFAJdkhywK0dBYgYF26dGEutxs1NbWoqa6i4KAAIMoyLMPgvbt0jvxr9pPo1btroVafyK/ytCiqgnC0vr7PldOoxZhPoKSSM7tfXV3d2SlqgOa/yIdzPlnTTUwYNdggiuI0LRuq24kDO/dGpz72kleQZYckUmjpLB8/YYL2zapvzB3bd5Dvvt1Cd1VUYOOGjdZLL72kj7lojGEZhg2AVOw/VDj0mmnSprLyatXvBU4z4vnomo7CdiW+2yZPTMfqExCoeB6I8Ga+3JnyfQagoMI1HAxdO5RQcAZKKbgomI/OmsMty/ZIIoWe1fj0Bx/UFy9aJF144YWKoigCIYT6/X5x6NCh8n333aesXLFSWLFihTV06FAdYEhrun/czQ+qhw8cjqheNzjnEAUK1eWA6nFB9Xtyj88N1e2EqsgQaK65PKPRGdNucPfo3C6czGQgCMKUwsLCyfmNPxNOOwWKior6WwxbM9mMufq9FxNDBvUKgjEcPny0vstlt8mUUpepZTFt2jTt9ddfFzeWlRFd1/n5gwcTl8vV4hZrmqY5ZcoU+7PPPlMBYNiAXjXrP5vtYTZzZjLZxM79R8J7Dx3L7q087vY4VdquOKR0bFdCO7UrlopCARmKrBDOBKgKdpSV1wz7xf1uVZFdBKzasqxe8Xg8ll/n6TitB9g2xnPGEfB5sp3alYjcMAFFwYKVG0zb0J22qaFP3z7WLb+6hY8YMYKMGD6cXDRmDO3Tpw9fsGBB05XwBJIkSR9//LE4cOBAA4Rg49adoTkfzo+LHjdM07L9Hpejf49Owf49O8miqkS+Wv/dlvtfnLN11I0PpUb/8sH4PU+8WvPx5yurju2prOt98TDXb352WSKezIAKUokgSTPz6zsngoVFX7o8BfyCIQOjbM/yjLljMWeHVxvXXDoi3LC08+eeey49cND5JgCuqE6uqE4OgEuyYm3fvsPkrbB8+XINgA1Keaf2baLajkVJvudrfuI5vIaz8GbGDn0TWfCXpw9MGjuqQlGUWiqIvDikGu3aFcev/Mm42rtvuX6/xxcwg6EiHios4qFQaFB+P05Hqx5QWlrqBGNDdcNE947tbCiqRAiFmUwb2/cdEQCgd58+lqqq9Lstm0XV4QIhBIQQOJxumIYu/P3dd/PVnmDs2LFiv/79bXCOg0eOe5at2ZiFoiCb1XJbo0DNLz/7d3jAhJtx1bTft1/0zX96MYJCSRZhWIIUq096Fyz+pvBv/1rUWZUlMaeVgIHMyq/rdLRqAMZYP0JpkWXb6Nm5PSMEoiAKiNTVW1XhmAQAl02axFRVPUVHY+hbW1sL3viPPAghwrhLLuENO4A0f9k6zglsRVVAVTl776Ozolfd8YSvfM+hIGeWCNuGqenQsxrqY2lolgVFESBSgDXo5JyDEjq2oCB0WfPaWueUxp/E7kAAEAKr63mlFIwBDhWJdJqlM2kRAIYNG4Zhw4YJADhjjc04ybChQ0GaZj3zGDBgAABwUIr1W3dLPKNZxKEYt9z/dPzV9z8rAqCMu/RS/Onll7F48WIsX74cf33rLVzz02vALAt6RoNh6gBnlmmd/IgilD/dtJ4fRCAQuDlUWMQVp1db+8mfo7x6I0/tWJK56acT9giiYAFgK1etNBhj7PpfTDGQGwje+AwfPsJIJpN2/txvypIlSwwAjEoyL/D7kmz3ssTsp+6tBWCVlJby+fPn5xc5wbLly3iHjh05AF5UVFh3yeiRe1SXl4cKi3mosJgHg8VX5vepJVr1AFEUVc45JFGwS0MBMZNMGb994uWqjqXFopBL28LtclNCCPnH++8Jzz77rDVs2DB78ODB9vTp081FixZSt9vdqn4AUBRFAABKAQ6IFXsO1j3+yruuQDAkLFu6BFdffTUAYMWKFdi5c2ezsuMuGYelS5agqLgIkUi04PqfjBYvv2hoOJZMgxACBvt3zQqcLaXFxXcFgiFeUtomm9jy7+orLhl97K2nH6zdvWhODIAGgK1bv77ZKs8aaPrudMyfN18HwERF5h3atsk8fNvkvQD4G2++wTnn3GY2//Wvf80BcFVV+cKFi/JV8A8+/JAD4FeOHx1L7Vh8rLi4NObxBXKeEAqNye9XPq2OkG6aaUIIREEQJ93+OEtkNEy97ecFnHMuiIoNgBw6dKjZxCcNNH13OnZU7AAAYjMGr1vJbtq+R3T7fLj++l8AAHbt2oU5c+ZAlBRomoaXX3k1XwVumDIFvfv2xaJVGwRFFD1vPj4tk0xlzJwXkPvz5fNp1QCU0gylFKlMVly3aXvg9cfulIhti20KAzTkd5nIuSbnrazy3wfnnK1YuSL3t2mjX7cOWZtxV5t27VDg9wO5oAkgBHZDlkhRpGY6Grlg5EiYhilW7DmAq6+bGLr84mH1yXQGBOTyoqKizvnyTWnVAKJITABIZTTcOnliXZ8B3f1mfRzuUEDp16ODAQDz5s4V6uvrc2dgZ0nlkUp77dp1gijLALg95ScXM0WWHalk6kSHu3XthocfehjgNkpKS/HII4/kqwFyp1MAIGYyukhUWRp/weCMppuMUCraNv91vnxTWjUA57wAHGCMmTdcMVYkjEs2YyCCqEyeeBEHwCKRiHj/Aw8wzvmpe+Bp4Jzz1157zc5mMoJtM3Rq3zZ2xTUTvR3aFOvHj1Ri757dJ2RnznwWO3bswNatWzFyxIhmehqJ1kUBgFOB2rAZAj6XSsAZOAcHbjr//PNbdp3TGYAxHmKcweVQrTaFQQlmbqBZOoMpV1yiFgYDCSIIePfvf5dnzJhhNBxsnhFbtmwxXn/9dZGKIrhtaa8//lsDLpfv2gkXMHBuvvHXt5rJ9+rVC0WFhc3eNWXr1m0AoJeGCiykMvjpuJGO80pDScO0QCnpcPjwgUvzyzTSqgEAWmTbHD6PyyoJ+Si3cv0zDBOewpDnmftuyXDbtiRVITNnzlTGjRtnLVu6VLcsy2ptXeCc2ytWrNCuvOpKqmU1kVmW9dhdN9dN+snYQutYDcaNGenu1bVLYvbrr6O8vDy/eIuUl5djU1kZ+vfpZrRtW6paqQxcwQL3hNHn6+lMFoRQcCJOzC/XSKsrdqiw+H1NN2/s3qlt3caP/6RyZjstO+fpgkAhelz61HueisyZt7SN4nQQPZMFANajZ09ryJAh6NK1KwpDQeJwOATLtNix48ft9evWkeUrvha4zQQA+iO3XR995om7g3Yqq5immTtYWVsWufim6Z6+/QYoa9euhtPpzG/aCTjnuHT8eHy9fDl7+9mHwrf+8upiLZaA6vdg3oKVtdfd+8dA0O8VOfiqaLj24vzypyUYKlooOzx88uXja9nBbwytfBHPbluYe7Yu5NauZZwdWZN5eOrPjwCwQClXHCoHORkNtvaECvx1H8z6XRU7tl43K5by7NaveHbbQm7sWMLNvSsyw/t3rwTAx4+fwKuOH2++8efiDb5hwwY+fsIEDoANHdi72ti1PGVVLOXZbQs53/s1P/T1R/X+QChVECjkwWBhTWlpaYuWPI0HFG2IxlLDHrv9+pqnHppapMeSzWRFSYIFaHc/+XI4lkzRWCKhLFv7bfCkzsbZdWJ9NIqLQulbrhmfnX7bzx2h0uICI54AYydni+xQsWrDtkO7DlbSfQePqC+986k/WFQi33zjFPTo0QOxWAwVO3di29at+G7LdwCgT7vpp/WzZkxzK1RwG5oOEAJJFGAxlh48+R6z8nitX5ElgNOh0Wj1phOVNdCaAYRgqHhXfTze9ZOXHqmZfNWlxVo8eeJHSglEh2pePnVG7XmlhdJzj93JbrzzCaabNrn4wkF0Y1k5jcSTIgCE/D67d7f2bMz5/TF6SD/VHQq5SCYraFntlKMwcA5CKVP8XsoJzA8++jx6zx/flOticTcAuYmkVVCgpF578v7sDb+4thDxhKg3dB65GAaSqmiX/Orh9H++2xl0Ox0QKMbW1NSsbKIDaM0AXbt29Ubr4gcty/St/+ilWJ+enYNawwEoGg5Ctu3cX3/7H16rW/fpa+7u425yxuJJe9+Kf9i+0qIgz2YNmFZuaEWBggoiYZzwrAa9Wcr8VAjJpcYpJZC9bmRiycTS1Zu0bzZ/x6PRlOr3qeao8/vZ4y8cLPsKQj4zlaH5aXRCCGS30/zZnU8lv1ixIeB1OSFQDKitrd3WTLA1A7Rr165tKq0dpBT8u8/+nGnftsivZfUTv0uSiOpwfcLhUBL3PPMX58dfLpO3LnhL692rS0iLJUAoPXFmyDk/kR/4IciSCOp0gAM5RZSCcE6RNaAZJ9vUFEIIZI/TnHL307G5S9cVet1OQ5aEblVVVZX5si1ug5QqxYJAJcMw7XRW09GQjW3EMEy07dLe++2OfZ5PF67Sy+a9qffu3TWkxRJAwwgyxsBY7tDjXDBMC1o8CT2eJHoiRfVYgmrxZKudBwBKCLhuWpVVYUESRYDzmGVZLV7Ha9EAtm35CKEwLVuIxpNCvgFEQUAmljDnzFtSVfbPVxwD+/cIavXxU+f0/ydEUUA8njIqq8KiLIkAQXU4HM5dX8mjRQNYllbLOWOGaUmHjtXYEJqLSU4VK9duOXLrtRMd/c/v6//f1HkAILKEg8drrGgsIYkCBQE/lC/TSIsGqKmp2cE5ygklZOvuAyQXUp/E1HS0Ly0Uhg/o3saoi/2v6jwAQBSxddcBW9MNJZeo5dvzRRpp0QAAAM4WqoqCDdv2EpiW1njWDwCWaaFf944dFFGSmu7j+VBKoTodEAXhrI6/OOdQVQWq3wtROHmp8kzhnNvrvq3gQuNREuiWfJlGWjWAIJAvVVlE+Z6DzqrjNVlJObkNE0Kg6QbsFhKhjdCGabPh2+3IaDqoeOpBUWt+I6kKvt2+G2+88ykymg5RavVj7kQqvhFJFKHHk9k131XITlUF48yilJ4SADXSqgHOC4c3EqCyPpF2Ld+4zYCi5Iu0CgEgOx14YOYbGPHzu3DXH16BrKoQKM2d8xX4oHrdUDxuqH4vVK8HiiyDEAKBUnDbxpQH/ojf/v4V3P/sbEhO9RRjqW4XFK+byy7VlN1OXfF5uCJLEGQRB45Uxw4fD0uyJAGc7KipqTm7NQAANgMm51igyBI+W7yacMYMeoZzXVYV7N69H3/+x3wAgGUzIOiHIApYtW4znnh2Nqbc+QQm3zED9z42C5/MW4SjNWEoThVSgRdSURAjB/YGAMyZuxi7du6DrOYGgBACURSsD75YdmDqQ88fHjNlemTktXfX3zp9ZtXB6nCMu5z8nfnLLMO0HLmgii1u1rg8Gk5UWoZRfOJ0KHeuLCt3Hz10LNm+bXFQy2r5YqdARAFV4ZPb7oCeXfCP9+bi1b99grJtu5rJAsAr782F1+3E0H49cMHgvujduyt8HheQO6DBoWPV6NmzC6DpADgY47RXx3Y+j1Plkfok2XPwKD9aXatrGc2CZRmrysq9iiQJ4AyE8H/l19eU7xtSGggFKupimR4vTL/t+PS7f9lGi9R/76ovSSKi8SR6TrwZ9fFTt19ZEtG9U3vIkoTDx6sRPc0lCa/LiZ2L30VJqACGcTKMVh0KIIq5nDoBOAcnDoWsWbq2auytMwJ+r0fhzNoWjUYHNFOYx+l7krsh8qBp4/mA1xXb9sUbcDsdfl1rPQprRPW4MPffK3Dro88j3nChqlvHtvjVtZPws0kXoXO7ElBKEa6LYWP5LixbuxlrNm/H3kNHkUxnQQlB907t8eKjd+DycaOhpU5eysqHcw6HywGb8+Sw6+7WKvYfKfS4nAC3bw2Hw3Py5ZvyvQYodbtDpsN5IBpLem7/2cSjs194qNisS0j5HyAtoXpc2L//MNZsKkewwIeLhw2AuzAIZLIwDRMcHKIggjoUQBBgJ9M4VhNGTbQeiiyh63lt4fS6oSXTrXsd51AcKizw1A33PpOYu2x9adDvJbZt7S8pLupdUVFx2ru5rWhtTiAQeo4KwkN1sYS27J1nYmMvGlZyptGfqsiAqgCMwcpoLV6EbIRSCkkUQcRc3GAZ5mnlOedwOFRwtzP7q7v+UPf+3CVtQoVBQsDBObsyEol8mV8mn+/vAQCv1xuQZGVvVjcD7YuDkS2fvyErouA1zuDi84+J6vPA1IzEb2bMSr/3xddFAZ9HoJSC2ebb0Wj0tnz5ljg1OmkBXdezDtUZVRXlqsrjtQ5d06MTJo52sqzW6jZ6Ap470JAcKmzThEApFIcK3nA97qzhHJIsQSrwsR3b94Sv+M1j1qI1m4uDfi+llMK27OWdOnWYUlVV1XqU1oQzMgAAZLOZLarqGOZ0qN1XlpWLl48YUH9ezy5uq0mipCVUjxNHq8KZg5VVh9t2bq/oGQ1bduyr8nvdkiSJ0hkbgXPIsgTJ7wPhPPXCXz6O3DR9prsmGg8U+DyEUgLG+Ny6aHhyVVXVGbvmGU2BRkpL3SHTdGzJ6la70kJ/3bzZT1p9+vUI8USKGoZ5ypogKTJWbtxW/eG/V1QeralXQ4UFQa7r6Z//5CLxsjFD2xHblk/3LdEUSZaQ0YzUkvVbErPe/pew/tuKkM/nESRRyGWRmDk3Eolel1/u+zhjDwCAVMrIqKq6WJGlkfWJdOe/fbqQC+DRUUP7E8ntkJlu5tK+nMPhdoGIQnrVf7YeXLiqrP2asq2lQ/t0M557cGpwyOA+JSyrCWeyk5CG3YR4nOmpD70QefzFv5RE41mv3+emuY8slmA2eygajT6QX/ZMOCsPaIIcChXNshm/qz6WYEMHdI+8+Mgd7MJRgwqIaSncZti0bffx2R9/maiqjcrdOrZ133fLtUKnrh39JJ0RtCYJzNYQBQGiywEuCebOHftjDz/3V3vp+u8K3U6HcCLdBv4pBZ9xLv/X8PSt+B4CgdALoiRNT6TSME0rc+3E0bEZd0wRBwzp4zu6+1By/6GjwuB+3RVPqEAlukG1TMthdONHkCiJgCKDU8JYVkv/Z+vu9F8/Xcg/W7Taoxum2+91gxCAM/s/hJCnwuHwonxdZ8s5GQAAgsGiB0DwNCFEjSVSEAUhPemiIYl7b75GGDN8gAuy7CTMJtAbwlhKAUoaQlgCDjAwZtmabh4P1+vb9xwyVpRt40tWbxJ37jvsZiAOv8cFSgk44xs5x6vRaO0H+e34oZyzAQCgoKCgryDIT4Pgas6BRCoN22Z6lw5tUpdeMNC4ZPgADOjRSRYoJfFEisdTGTtSn0B1pJ5XVkew/0gVOXCkWqisqpVjiZTCOZddTgdUWQbnzCDgiwD+l0gk8lV+3efKf8UAjYRCJRdxbt9OKC4noF7dtJDOZME5Y26XU6OUcN0wBcuyiW0zgXEuUEKIKIqQJRGyJEGgBJwzg4NsBMV8yvnn4XB4X35d/y3+qwZoJBgMtuGUTiAgk8AxEiDn8VxmH4TmMjiNFTecG9QTYB8I+ZYSvoYQsrampuZgntofhR/FAHmIoVDbTlywenKTyaIo2g6HUxMETnTb1ohtH9F1b3U4XHHqd/P/AP8PmX3MFfoL7wAAAAAASUVORK5CYII="


# ==================== UI 定义 ====================
class main_Ui_Form(object):
    def setupUi(self, widget):
        widget.setObjectName("workspace")
        layout = QtWidgets.QVBoxLayout(widget)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(16)

        toolbar = QHBoxLayout()
        title = QLabel("FP-DataHelper")
        title.setObjectName("appTitle")
        toolbar.addWidget(title)
        toolbar.addStretch()
        self.batch = QPushButton("批量执行…")
        self.option = QPushButton("设置…")
        for button in (self.batch, self.option):
            toolbar.addWidget(button)
        layout.addLayout(toolbar)

        panels = QtWidgets.QSplitter(Qt.Horizontal)
        panels.setChildrenCollapsible(False)
        panels.setHandleWidth(14)
        layout.addWidget(panels, stretch=1)

        task_panel = QtWidgets.QFrame()
        task_panel.setObjectName("panel")
        task_panel.setMinimumWidth(355)
        task = QVBoxLayout(task_panel)
        task.setContentsMargins(19, 17, 19, 17)
        task.setSpacing(12)
        task_title = QLabel("处理任务")
        task_title.setObjectName("sectionTitle")
        task.addWidget(task_title)
        form = QtWidgets.QFormLayout()
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        form.setVerticalSpacing(10)
        self.ChooseMethods = QComboBox()
        self.ChooseMethods.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.ChooseMethods.setMinimumContentsLength(12)
        form.addRow("处理方法", self.ChooseMethods)

        self.file = QLineEdit()
        self.file.setPlaceholderText("工作簿路径")
        self.choosefile = QPushButton("选择…")
        input_row = QHBoxLayout()
        input_row.addWidget(self.file, stretch=1)
        input_row.addWidget(self.choosefile)
        form.addRow("Excel 文件", input_row)
        form.labelForField(input_row).setBuddy(self.file)

        task.addLayout(form)
        self.parameters = MethodParameterForm(PROGRAM_DIR / "Methods")
        task.addWidget(self.parameters)

        self.sort_options = QWidget()
        sort_actions = QHBoxLayout(self.sort_options)
        sort_actions.setContentsMargins(0, 0, 0, 0)
        self.preview_sort = QPushButton("预览分组")
        self.audit_sort = QCheckBox("在结果中附加复核表")
        sort_actions.addWidget(self.preview_sort)
        sort_actions.addWidget(self.audit_sort)
        sort_actions.addStretch(1)
        task.addWidget(self.sort_options)

        self.threshold_options = QWidget()
        threshold_actions = QHBoxLayout(self.threshold_options)
        threshold_actions.setContentsMargins(0, 0, 0, 0)
        self.trace_threshold = QCheckBox("附加阈值来源")
        self.configure_oav = QPushButton("设置 OAV 排名…")
        threshold_actions.addWidget(self.trace_threshold)
        threshold_actions.addWidget(self.configure_oav)
        threshold_actions.addStretch(1)
        task.addWidget(self.threshold_options)

        task.addStretch(1)
        self.run = QPushButton("运行任务")
        self.run.setObjectName("primary")
        task.addWidget(self.run)
        panels.addWidget(task_panel)

        log_panel = QtWidgets.QFrame()
        log_panel.setObjectName("panel")
        log_panel.setMinimumWidth(320)
        logs = QVBoxLayout(log_panel)
        logs.setContentsMargins(19, 17, 19, 17)
        logs.setSpacing(10)
        log_header = QHBoxLayout()
        log_title = QLabel("运行日志")
        log_title.setObjectName("sectionTitle")
        log_header.addWidget(log_title)
        log_header.addStretch(1)
        self.clear_btn = QPushButton("清空日志")
        log_header.addWidget(self.clear_btn)
        logs.addLayout(log_header)
        self.output_area = QtWidgets.QPlainTextEdit()
        self.output_area.setReadOnly(True)
        self.output_area.setFont(QtGui.QFont("Consolas", 10))
        logs.addWidget(self.output_area, stretch=1)

        input_controls = QHBoxLayout()
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("回应查询提示，回车发送")
        self.send_btn = QPushButton("发送")
        input_controls.addWidget(self.cmd_input, stretch=1)
        input_controls.addWidget(self.send_btn)
        logs.addLayout(input_controls)
        results = QHBoxLayout()
        results.addStretch()
        self.reuse_result = QPushButton("结果作为输入")
        self.open_result = QPushButton("打开结果")
        results.addWidget(self.reuse_result)
        results.addWidget(self.open_result)
        logs.addLayout(results)
        panels.addWidget(log_panel)
        panels.setStretchFactor(0, 2)
        panels.setStretchFactor(1, 3)
        panels.setSizes([430, 620])

        footer = QHBoxLayout()
        self.status = QLabel("就绪")
        self.status.setObjectName("taskStatus")
        footer.addWidget(self.status)
        footer.addStretch()
        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedSize(135, 7)
        self.progress.hide()
        footer.addWidget(self.progress)
        layout.addLayout(footer)
        widget.setStyleSheet("""
            QWidget#workspace { background: #eef3f6; color: #213541; }
            QFrame#panel { background: #ffffff; border: 1px solid #d4dfe5; border-radius: 11px; }
            QLabel, QCheckBox { color: #213541; }
            QLabel#appTitle { font-size: 24px; font-weight: 700; color: #153842; }
            QLabel#sectionTitle { font-size: 16px; font-weight: 700; color: #153842; }
            QLabel#taskStatus { color: #3c5865; }
            QPushButton { min-height: 30px; padding: 1px 10px; color: #213541; background: #ffffff;
                border: 1px solid #bdcdd6; border-radius: 6px; }
            QPushButton:hover { border-color: #23776e; background: #eef8f6; }
            QPushButton:focus { border: 2px solid #23776e; }
            QPushButton:disabled { color: #687d87; background: #f4f6f8; border-color: #dbe4e9; }
            QPushButton#primary { min-height: 38px; font-weight: 700; color: white; background: #17665d;
                border-color: #17665d; }
            QPushButton#primary:hover { background: #13564f; }
            QPushButton#primary:disabled { color: #5f7778; background: #e2eeee; border-color: #c5dada; }
            QLineEdit, QComboBox, QPlainTextEdit { padding: 4px 7px; background: #ffffff; color: #213541;
                border: 1px solid #bdcdd6; border-radius: 6px; selection-background-color: #17665d; }
            QLineEdit, QComboBox { min-height: 23px; }
            QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { border-color: #23776e; }
            QLineEdit:disabled { background: #f4f6f8; color: #687d87; }
            QProgressBar { background: #d6e4e8; border-radius: 3px; }
            QProgressBar::chunk { background: #17665d; border-radius: 3px; }
        """)


# ==================== 工具函数 ====================
# 配置文件路径
CONFIG_DIR = PROGRAM_DIR / "config"
USER_DATA_DIR = PROGRAM_DIR / "user_data"
SETTINGS_FILE = USER_DATA_DIR / "settings.json"
BUILTIN_WORKFLOWS_FILE = PROGRAM_DIR / "builtin_workflows.json"
USER_WORKFLOWS_FILE = USER_DATA_DIR / "user_workflows.json"


def user_config_path(path):
    """旧安装的配置在首次写入新位置之前仍可读取。"""
    return path if path.exists() else CONFIG_DIR / path.name


def save_user_config(path, data):
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            json.dump(data, stream, indent=4, ensure_ascii=False)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def load_settings():
    """加载设置"""
    default = {"auto_check_update": True}
    if user_config_path(SETTINGS_FILE).exists():
        try:
            with user_config_path(SETTINGS_FILE).open(encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return default

def save_settings(settings):
    """保存设置"""
    save_user_config(SETTINGS_FILE, settings)

def load_workflows():
    """加载预设工作流（合并内置和用户）"""
    workflows = load_builtin_workflows()
    # 加载用户预设
    if user_config_path(USER_WORKFLOWS_FILE).exists():
        try:
            with user_config_path(USER_WORKFLOWS_FILE).open(encoding="utf-8") as f:
                workflows.update(json.load(f))
        except:
            pass
    return workflows

def load_builtin_workflows():
    """加载内置预设"""
    path = BUILTIN_WORKFLOWS_FILE
    if not path.is_file():
        path = CONFIG_DIR / path.name
    try:
        with path.open(encoding="utf-8") as stream:
            workflows = json.load(stream)
        return workflows if isinstance(workflows, dict) else {}
    except (OSError, ValueError):
        return {}

def get_folders(path):
    return [folder.name for folder in Path(path).iterdir()
            if folder.name.casefold() != RETIRED_SORTER.casefold()
            and (folder / "__init__.py").is_file()]


# ==================== 批量执行相关类 ====================
class AddTaskDialog(QDialog):
    def __init__(self, methods, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加方法")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        method_row = QtWidgets.QFormLayout()
        self.method_combo = QComboBox()
        self.method_combo.addItem("请选择方法")
        for method in methods:
            self.method_combo.addItem(METHOD_PRESENTATION.get(method, (method,))[0], method)
        method_row.addRow("处理方法", self.method_combo)
        layout.addLayout(method_row)

        self.parameters = MethodParameterForm(PROGRAM_DIR / "Methods")
        layout.addWidget(self.parameters)
        self.method_combo.currentIndexChanged.connect(self.on_method_changed)

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        buttons.button(QtWidgets.QDialogButtonBox.Ok).setText("确定")
        buttons.button(QtWidgets.QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def on_method_changed(self, index):
        self.parameters.set_method(self.method_combo.itemData(index))

    def get_task(self):
        method = self.method_combo.currentData()
        if method is None:
            return None
        first, second, third = self.parameters.values()
        return {"method": method, "para1": first, "para2": second, "para3": third}


class BatchDialog(QDialog):
    """批量执行对话框"""
    def __init__(self, methods, parent=None):
        super().__init__(parent)
        self.setWindowTitle("批量执行")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setMinimumSize(700, 450)
        self.methods = methods
        self.task_queue = []
        
        layout = QVBoxLayout(self)
        
        # 任务表格
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["#", "方法", "参数1", "参数2", "参数3"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)
        
        # 操作按钮
        btn_layout = QHBoxLayout()
        add_btn = QPushButton("添加方法")
        add_btn.clicked.connect(self.add_task)
        delete_btn = QPushButton("删除选中")
        delete_btn.clicked.connect(self.remove_task)
        up_btn = QPushButton("↑")
        up_btn.setMaximumWidth(40)
        up_btn.clicked.connect(self.move_up)
        down_btn = QPushButton("↓")
        down_btn.setMaximumWidth(40)
        down_btn.clicked.connect(self.move_down)
        
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(delete_btn)
        btn_layout.addWidget(up_btn)
        btn_layout.addWidget(down_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        # 输入文件选择
        file_layout = QHBoxLayout()
        file_layout.addWidget(QLabel("输入文件:"))
        self.file_input = QLineEdit()
        self.file_input.setPlaceholderText("选择第一个任务的输入文件")
        file_layout.addWidget(self.file_input, stretch=1)
        file_btn = QPushButton("选择文件")
        file_btn.clicked.connect(self.select_file)
        file_layout.addWidget(file_btn)
        layout.addLayout(file_layout)
        
        # 预设工作流
        workflow_layout = QHBoxLayout()
        workflow_layout.addWidget(QLabel("预设工作流:"))
        self.workflow_combo = QComboBox()
        self.workflow_combo.addItem("自定义")
        workflows = load_workflows()
        self.workflow_combo.addItems(workflows.keys())
        self.workflow_combo.currentTextChanged.connect(self.load_workflow)
        workflow_layout.addWidget(self.workflow_combo, stretch=1)
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self.save_workflow)
        workflow_layout.addWidget(save_btn)
        delete_btn = QPushButton("删除")
        delete_btn.clicked.connect(self.delete_workflow)
        workflow_layout.addWidget(delete_btn)
        layout.addLayout(workflow_layout)
        
        # 执行/取消按钮
        exec_layout = QHBoxLayout()
        exec_layout.addStretch()
        exec_btn = QPushButton("执行")
        exec_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        exec_layout.addWidget(exec_btn)
        exec_layout.addWidget(cancel_btn)
        layout.addLayout(exec_layout)
    
    def add_task(self):
        """添加任务"""
        dialog = AddTaskDialog(self.methods, self)
        if dialog.exec_() == QDialog.Accepted:
            task = dialog.get_task()
            if task:
                self.task_queue.append(task)
                self.update_table()
    
    def select_file(self):
        """选择输入文件"""
        file_name, _ = QFileDialog.getOpenFileName(
            self, "选择文件", "", 
            "Excel 工作簿 (*.xlsx)"
        )
        if file_name:
            self.file_input.setText(file_name)
    
    def remove_task(self):
        """删除选中任务"""
        row = self.table.currentRow()
        if row >= 0:
            self.task_queue.pop(row)
            self.update_table()
    
    def move_up(self):
        """上移选中任务"""
        row = self.table.currentRow()
        if row > 0:
            self.task_queue[row], self.task_queue[row-1] = self.task_queue[row-1], self.task_queue[row]
            self.update_table()
            self.table.selectRow(row-1)
    
    def move_down(self):
        """下移选中任务"""
        row = self.table.currentRow()
        if 0 <= row < len(self.task_queue) - 1:
            self.task_queue[row], self.task_queue[row+1] = self.task_queue[row+1], self.task_queue[row]
            self.update_table()
            self.table.selectRow(row+1)
    
    def load_workflow(self, name=None):
        """加载预设工作流"""
        if name is None:
            name = self.workflow_combo.currentText()
        if name == "自定义":
            return
        
        workflows = load_workflows()
        if name in workflows:
            self.task_queue = workflows[name].copy()
            self.update_table()
    
    def save_workflow(self):
        """保存当前任务队列为预设工作流"""
        if not self.task_queue:
            QMessageBox.warning(self, "保存失败", "任务队列为空，无法保存")
            return
        
        # 弹出输入对话框获取名称
        name, ok = QInputDialog.getText(self, "保存预设", "请输入预设名称:")
        if not ok or not name.strip():
            return
        
        name = name.strip()
        
        # 检查是否为内置预设名称
        builtin_workflows = load_builtin_workflows()
        if name in builtin_workflows:
            QMessageBox.warning(self, "保存失败", f"'{name}' 是内置预设名称，请使用其他名称")
            return
        
        # 加载用户预设
        user_workflows = {}
        if user_config_path(USER_WORKFLOWS_FILE).exists():
            try:
                with user_config_path(USER_WORKFLOWS_FILE).open(encoding="utf-8") as f:
                    user_workflows = json.load(f)
            except:
                pass
        
        # 检查是否已存在
        if name in user_workflows:
            reply = QMessageBox.question(
                self, "覆盖确认",
                f"预设 '{name}' 已存在，是否覆盖？",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return
        
        # 保存（不包含 input_file）
        save_queue = []
        for task in self.task_queue:
            save_queue.append({
                "method": task["method"],
                "para1": task.get("para1", ""),
                "para2": task.get("para2", ""),
                "para3": task.get("para3", "")
            })
        
        user_workflows[name] = save_queue
        
        # 写入用户预设文件
        try:
            save_user_config(USER_WORKFLOWS_FILE, user_workflows)
            
            # 更新下拉框
            all_workflows = load_workflows()
            self.workflow_combo.clear()
            self.workflow_combo.addItem("自定义")
            self.workflow_combo.addItems(all_workflows.keys())
            self.workflow_combo.setCurrentText(name)
            
            QMessageBox.information(self, "保存成功", f"预设 '{name}' 已保存")
        except Exception as e:
            QMessageBox.critical(self, "保存失败", f"保存失败: {str(e)}")
    
    def delete_workflow(self):
        """删除选中的预设工作流"""
        name = self.workflow_combo.currentText()
        if name == "自定义":
            return
        
        # 检查是否为内置预设
        builtin_workflows = load_builtin_workflows()
        if name in builtin_workflows:
            QMessageBox.warning(self, "删除失败", f"'{name}' 是内置预设，无法删除")
            return
        
        reply = QMessageBox.question(
            self, "删除确认",
            f"确定要删除预设 '{name}' 吗？",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        
        # 加载并删除用户预设
        user_workflows = {}
        if user_config_path(USER_WORKFLOWS_FILE).exists():
            try:
                with user_config_path(USER_WORKFLOWS_FILE).open(encoding="utf-8") as f:
                    user_workflows = json.load(f)
            except:
                pass
        
        if name in user_workflows:
            del user_workflows[name]
            
            try:
                save_user_config(USER_WORKFLOWS_FILE, user_workflows)
                
                # 更新下拉框
                all_workflows = load_workflows()
                self.workflow_combo.clear()
                self.workflow_combo.addItem("自定义")
                self.workflow_combo.addItems(all_workflows.keys())
                
                QMessageBox.information(self, "删除成功", f"预设 '{name}' 已删除")
            except Exception as e:
                QMessageBox.critical(self, "删除失败", f"删除失败: {str(e)}")
    
    def update_table(self):
        """更新表格显示"""
        self.table.setRowCount(len(self.task_queue))
        for i, task in enumerate(self.task_queue):
            self.table.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            self.table.setItem(i, 1, QTableWidgetItem(task["method"]))
            self.table.setItem(i, 2, QTableWidgetItem(task.get("para1", "")))
            self.table.setItem(i, 3, QTableWidgetItem(task.get("para2", "")))
            self.table.setItem(i, 4, QTableWidgetItem(task.get("para3", "")))
    
    def get_task_queue(self):
        """获取任务队列和输入文件"""
        input_file = self.file_input.text() or ""
        return self.task_queue, input_file


class BatchExecutor(QObject):
    task_started = pyqtSignal(int, str)
    task_finished = pyqtSignal(int, str)
    task_failed = pyqtSignal(int, str)
    all_finished = pyqtSignal()
    cancelled = pyqtSignal()
    output_ready = pyqtSignal(str)

    def __init__(self, task_queue, parent=None):
        super().__init__(parent)
        self.task_queue = task_queue
        self.current_index = 0
        self.input_file = task_queue[0].get("input_file", "") if task_queue else ""
        self.job = None
        self.active = False
        self.awaiting_decision = False
        self.skipped = 0

    def start(self):
        self.active = True
        self.execute_next()

    def execute_next(self):
        if not self.active:
            return
        if self.current_index >= len(self.task_queue):
            self.active = False
            self.all_finished.emit()
            return

        task = self.task_queue[self.current_index]
        method = task["method"]
        self.job = MethodProcess(self)
        self.job.output_ready.connect(self.output_ready)
        self.job.succeeded.connect(self.on_success)
        self.job.failed.connect(self.on_failure)
        self.job.cancelled.connect(self.on_cancelled)
        self.task_started.emit(self.current_index, method)
        self.job.start(method, {
            "Para1": task.get("para1", ""),
            "Para2": task.get("para2", ""),
            "Para3": task.get("para3", ""),
            "File": self.input_file,
        })

    def release_job(self):
        if self.job is not None:
            self.job.deleteLater()
            self.job = None

    def on_success(self, path):
        self.release_job()
        self.input_file = path
        self.task_finished.emit(self.current_index, path)
        self.current_index += 1
        QTimer.singleShot(0, self.execute_next)

    def on_failure(self, error):
        self.release_job()
        self.awaiting_decision = True
        self.task_failed.emit(self.current_index, error)

    def resolve_failure(self, *, skip):
        if not self.active or not self.awaiting_decision:
            return
        self.awaiting_decision = False
        if skip:
            self.skipped += 1
            self.current_index += 1
        QTimer.singleShot(0, self.execute_next)

    def on_cancelled(self):
        self.release_job()
        self.active = False
        self.cancelled.emit()

    def send_input(self, text):
        return self.job is not None and self.job.send_input(text)

    def stop(self):
        if self.active:
            if self.job is not None:
                self.job.stop()
            else:
                self.on_cancelled()


# ==================== 主窗口 ====================
class MainForm(QMainWindow, main_Ui_Form):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"FP-DataHelper - {__version__}")
        self.resize(1100, 680)
        self.setMinimumSize(770, 500)
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        self.setupUi(central_widget)

        self.job = None
        self.batch_executor = None
        self.close_requested = False
        self.last_result = None
        self.concentrations = {}
        self.method_values = {}
        self.selected_method = None

        methods = get_folders(PROGRAM_DIR / "Methods")
        self.ChooseMethods.addItem("请选择方法")
        for method in METHOD_PRESENTATION:
            if method in methods:
                self.ChooseMethods.addItem(METHOD_PRESENTATION[method][0], method)
        for method in sorted(set(methods) - METHOD_PRESENTATION.keys()):
            self.ChooseMethods.addItem(method, method)
        self.ChooseMethods.currentIndexChanged.connect(self.Methods_changed)
        self.file.textChanged.connect(self.input_changed)

        self.choosefile.clicked.connect(self.openFile)
        self.batch.clicked.connect(self.batch_clicked)
        self.option.clicked.connect(self.option_clicked)
        self.preview_sort.clicked.connect(self.preview_clicked)
        self.configure_oav.clicked.connect(self.configure_concentrations)
        self.run.clicked.connect(self.run_clicked)
        self.clear_btn.clicked.connect(self.clear_output)
        self.reuse_result.clicked.connect(self.reuse_last_result)
        self.open_result.clicked.connect(self.open_last_result)

        self.cmd_input.returnPressed.connect(self.send_input)
        self.send_btn.clicked.connect(self.send_input)
        self.set_input_enabled(False)
        self.Methods_changed(0)

        self.updater = Updater(__repo__, __version__)
        self.check_thread = None
        self.download_thread = None
        self.download_cancelled = False
        self.pending_update = None
        self._is_manual_check = False
        if load_settings().get("auto_check_update", True):
            self._check_update()

    def openFile(self):
        fileName, _ = QFileDialog.getOpenFileName(self, "选择文件", "", "Excel 工作簿 (*.xlsx)")
        if fileName:
            self.file.setText(fileName)

    def Methods_changed(self, index):
        if self.selected_method:
            self.method_values[self.selected_method] = self.parameters.values()
        method = self.ChooseMethods.itemData(index)
        self.selected_method = method
        self.parameters.set_method(method, self.method_values.get(method, ("", "", "")))
        self.ChooseMethods.setToolTip(method or "")
        self.sort_options.setVisible(method == "Sorter-0.1.0")
        self.threshold_options.setVisible(method == "Threshold_Full")
        self.update_actions()

    def update_actions(self):
        busy = self.job is not None or self.batch_executor is not None
        ready = bool(self.selected_method and self.file.text().strip())
        self.run.setEnabled(busy or ready)
        self.preview_sort.setEnabled(not busy and bool(self.file.text().strip()))
        self.open_result.setEnabled(not busy and self.last_result is not None)
        self.reuse_result.setEnabled(not busy and self.last_result is not None)

    def input_changed(self, filename):
        self.file.setToolTip(filename)
        self.concentrations.clear()
        self.configure_oav.setText("设置 OAV 排名…")
        self.update_actions()

    def set_task_busy(self, busy, *, batch=False):
        self.run.setText(("停止批量" if batch else "停止任务") if busy else "运行任务")
        controls = (self.ChooseMethods, self.file, self.choosefile, self.parameters,
                    self.sort_options, self.threshold_options, self.batch, self.option)
        for widget in controls:
            widget.setEnabled(not busy)
        self.progress.setVisible(busy)
        self.update_actions()

    def open_last_result(self):
        if self.last_result and not QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(self.last_result)):
            self.append_output(f"无法打开结果文件：{self.last_result}")

    def reuse_last_result(self):
        if self.last_result:
            self.file.setText(self.last_result)

    def configure_concentrations(self):
        dialog = OavColumnsDialog(self.concentrations, parent=self)
        if dialog.exec_() == QDialog.Accepted:
            self.concentrations = dialog.mapping
            count = len(self.concentrations)
            self.configure_oav.setText(f"OAV 排名（{count} 列）…" if count else "设置 OAV 排名…")

    def preview_clicked(self):
        filename = self.input_workbook()
        if filename:
            self.start_single("Sorter-0.1.0", {"File": filename, "Para2": self.parameters.values()[1], "Preview": True},
                              kind="preview", label="检查表头和分组")

    def batch_clicked(self):
        """打开批量执行对话框"""
        methods = get_folders(PROGRAM_DIR / "Methods")
        dialog = BatchDialog(methods, self)
        
        # 如果主窗口有文件选择，预填到对话框
        if self.file.text():
            dialog.file_input.setText(self.file.text())
        
        if dialog.exec_() == QDialog.Accepted:
            task_queue, input_file = dialog.get_task_queue()
            if not task_queue:
                self.append_output("任务队列为空")
                return
            
            # 检查输入文件
            if not input_file:
                self.append_output("请先选择输入文件")
                return
            task_queue[0]["input_file"] = os.path.abspath(input_file)
            
            self.append_output("=" * 40)
            self.append_output("开始批量执行")
            self.append_output(f"共 {len(task_queue)} 个任务")
            self.append_output("=" * 40)
            
            # 创建执行器
            self.batch_executor = BatchExecutor(task_queue, self)
            self.set_task_busy(True, batch=True)
            self.batch_executor.task_started.connect(self.on_batch_task_started)
            self.batch_executor.task_finished.connect(self.on_batch_task_finished)
            self.batch_executor.task_failed.connect(self.on_batch_task_failed)
            self.batch_executor.all_finished.connect(self.on_batch_all_finished)
            self.batch_executor.cancelled.connect(self.on_batch_cancelled)
            self.batch_executor.output_ready.connect(self.append_output)
            self.batch_executor.start()
    
    def on_batch_task_started(self, index, method):
        """批量任务开始"""
        self.set_input_enabled(True)
        self.status.setText(f"正在执行批量任务 {index + 1}…")
        self.append_output(f"\n>>> 执行任务 {index + 1}: {method}")
        self.append_output("-" * 30)
    
    def on_batch_task_finished(self, index, output_file):
        """批量任务完成"""
        self.set_input_enabled(False)
        self.append_output(f"任务 {index + 1} 完成")
        if output_file:
            self.last_result = output_file
            self.append_output(f"输出文件: {output_file}")
    
    def on_batch_task_failed(self, index, error):
        self.set_input_enabled(False)
        self.append_output(f"任务 {index + 1} 失败：{error}")
        dialog = QMessageBox(QMessageBox.Warning, "任务失败",
                             f"任务 {index + 1} 失败。跳过后将继续使用该任务的输入文件。", parent=self)
        retry = dialog.addButton("重试当前任务", QMessageBox.AcceptRole)
        skip = dialog.addButton("跳过并继续", QMessageBox.ActionRole)
        stop = dialog.addButton("终止批量", QMessageBox.RejectRole)
        dialog.setEscapeButton(stop)
        dialog.exec_()

        clicked = dialog.clickedButton()
        if clicked in (retry, skip):
            if clicked == skip:
                self.append_output(f"已跳过任务 {index + 1}")
            self.batch_executor.resolve_failure(skip=clicked == skip)
        else:
            self.batch_executor.stop()

    def on_batch_all_finished(self):
        skipped = self.batch_executor.skipped
        summary = f"批量执行完成（跳过 {skipped} 个任务）" if skipped else "批量执行完成"
        self.finish_batch(summary)

    def on_batch_cancelled(self):
        self.finish_batch("批量执行已终止")

    def finish_batch(self, summary):
        self.append_output(summary)
        self.status.setText(summary)
        self.set_input_enabled(False)
        self.batch_executor.deleteLater()
        self.batch_executor = None
        self.set_task_busy(False)
        self.after_task()

    def option_clicked(self):
        """打开设置对话框"""
        settings = load_settings()
        
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("设置")
        dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        dialog.setMinimumWidth(350)
        
        layout = QtWidgets.QVBoxLayout(dialog)
        
        # 自动更新开关
        auto_update_check = QtWidgets.QCheckBox("启动时自动检查更新")
        auto_update_check.setChecked(settings.get("auto_check_update", True))
        layout.addWidget(auto_update_check)
        
        # 手动检查更新按钮
        check_update_btn = QtWidgets.QPushButton("立即检查更新")
        check_update_btn.clicked.connect(lambda: self._manual_check_update(dialog))
        layout.addWidget(check_update_btn)
        
        layout.addSpacing(20)
        
        # 确定/取消按钮
        btn_layout = QtWidgets.QHBoxLayout()
        ok_btn = QtWidgets.QPushButton("确定")
        cancel_btn = QtWidgets.QPushButton("取消")
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)
        
        ok_btn.clicked.connect(dialog.accept)
        cancel_btn.clicked.connect(dialog.reject)
        
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            settings["auto_check_update"] = auto_update_check.isChecked()
            save_settings(settings)
    
    def _manual_check_update(self, parent_dialog):
        """手动检查更新"""
        parent_dialog.accept()  # 关闭设置对话框
        self._check_update(force=True)

    def clear_output(self):
        self.output_area.clear()

    def append_output(self, text):
        self.output_area.appendPlainText(text.rstrip('\n\r'))

    def send_input(self):
        target = self.batch_executor or self.job
        text = self.cmd_input.text()
        if target is not None and target.send_input(text):
            self.append_output(f">>> {text or '(回车)'}")
            self.cmd_input.clear()

    def set_input_enabled(self, enabled):
        self.cmd_input.setEnabled(enabled)
        self.send_btn.setEnabled(enabled)
        if enabled:
            self.cmd_input.setFocus()
        else:
            self.cmd_input.clear()

    def input_workbook(self):
        filename = Path(self.file.text().strip())
        if filename.suffix.lower() != ".xlsx" or not filename.is_file():
            self.status.setText("请选择有效的 Excel 工作簿")
            self.append_output("请选择或输入有效的 .xlsx 文件路径。")
            return None
        return str(filename.resolve())

    def run_clicked(self):
        target = self.batch_executor or self.job
        if target is not None:
            target.stop()
            return
        method = self.selected_method
        if not method or not (filename := self.input_workbook()):
            return
        first, second, third = self.parameters.values()
        first = first.strip()
        if method == "RI_Calculator" and first:
            first = str(Path(first).resolve())
        parameters = {"Para1": first, "Para2": second, "Para3": third, "File": filename}
        if method == "Sorter-0.1.0":
            parameters["Audit"] = self.audit_sort.isChecked()
        elif method == "Threshold_Full":
            parameters["TraceThresholds"] = self.trace_threshold.isChecked()
            if self.concentrations:
                parameters.update(OavColumns=self.concentrations, OavMedium="water")
        self.start_single(method, parameters, kind="task", label=self.ChooseMethods.currentText())

    def start_single(self, method, parameters, *, kind, label):
        self.job_kind = kind
        self.job = MethodProcess(self)
        self.set_task_busy(True)
        self.set_input_enabled(kind == "task")
        self.status.setText(f"正在{label}…")
        self.append_output(f"开始执行：{label}")
        self.job.output_ready.connect(self.append_output)
        self.job.succeeded.connect(self.on_single_success)
        self.job.failed.connect(self.on_single_failure)
        self.job.cancelled.connect(self.on_single_cancelled)
        self.job.start(method, parameters)

    def on_single_success(self, path):
        if self.job_kind == "preview":
            try:
                show_alignment_preview(path, self)
            except (OSError, ValueError) as error:
                self.append_output(f"无法显示预览窗口：{error}")
        else:
            self.last_result = path
        self.finish_single(f"执行完成，输出文件：{path}", "已完成")

    def on_single_failure(self, error):
        self.finish_single(f"执行失败：{error}", "执行失败")

    def on_single_cancelled(self):
        self.finish_single("执行已终止", "已停止")

    def finish_single(self, summary, status):
        self.append_output(summary)
        self.status.setText(status)
        self.set_input_enabled(False)
        self.job.deleteLater()
        self.job = None
        self.set_task_busy(False)
        self.after_task()

    # ==================== 更新相关方法 ====================
    def _check_update(self, force=False):
        """启动后台检查更新
        force: True表示强制检查（手动），False表示根据设置决定
        """
        if not force:
            settings = load_settings()
            if not settings.get("auto_check_update", True):
                return
        
        if ((self.check_thread and self.check_thread.isRunning())
                or (self.download_thread and self.download_thread.isRunning())):
            return

        self._is_manual_check = force  # 记录是否手动检查
        
        self.check_thread = CheckThread(self.updater)
        self.check_thread.update_found.connect(self._on_update_found)
        self.check_thread.check_done.connect(self._on_check_done)
        self.check_thread.check_failed.connect(self._on_check_failed)
        self.check_thread.finished.connect(self.resume_close)
        self.check_thread.start()
    
    def _on_check_done(self):
        """检查完成，无更新"""
        if self._is_manual_check and not self.close_requested:
            QMessageBox.information(self, "检查更新", "当前已是最新版本！")
    
    def _on_check_failed(self, error: str):
        """检查失败"""
        if self._is_manual_check and not self.close_requested:
            QMessageBox.warning(self, "检查更新", f"检查更新失败：\n{error}")

    def after_task(self):
        if self.close_requested:
            self.resume_close()
        elif self.pending_update:
            info, self.pending_update = self.pending_update, None
            QTimer.singleShot(0, lambda: self._on_update_found(info))

    def resume_close(self):
        if self.close_requested:
            QTimer.singleShot(0, self.close)

    def closeEvent(self, event):
        target = self.batch_executor or self.job
        checking = self.check_thread and self.check_thread.isRunning()
        downloading = self.download_thread and self.download_thread.isRunning()
        if not target and not checking and not downloading:
            super().closeEvent(event)
            return
        self.close_requested = True
        event.ignore()
        if target:
            target.stop()
        if downloading:
            self._cancel_download()

    def _on_update_found(self, info: dict):
        """发现新版本时弹窗提示"""
        if self.close_requested:
            return
        if self.job or self.batch_executor:
            self.pending_update = info
            return
        version = info["version"]
        changelog = info["changelog"]
        
        msg = QMessageBox(self)
        msg.setWindowTitle("发现新版本")
        msg.setIcon(QMessageBox.Information)
        msg.setText(f"发现新版本 v{version}")
        msg.setInformativeText(f"更新内容：\n{changelog}")
        
        update_btn = msg.addButton("立即更新", QMessageBox.AcceptRole)
        skip_btn = msg.addButton("跳过此版本", QMessageBox.RejectRole)
        later_btn = msg.addButton("稍后再说", QMessageBox.RejectRole)
        
        msg.exec_()
        
        clicked = msg.clickedButton()
        if clicked == update_btn:
            self._start_download(info["download_url"])
        elif clicked == skip_btn:
            # TODO: 保存跳过的版本号到本地配置
            pass

    def _start_download(self, url: str):
        """开始下载更新"""
        self.download_cancelled = False
        self.progress_dialog = QProgressDialog("正在下载更新...", "取消", 0, 100, self)
        self.progress_dialog.setAutoClose(False)
        self.progress_dialog.setWindowTitle("下载更新")
        self.progress_dialog.setWindowModality(QtCore.Qt.WindowModal)
        self.progress_dialog.setMinimumDuration(0)
        self.progress_dialog.setValue(0)
        
        self.download_thread = DownloadThread(self.updater, url)
        self.download_thread.progress.connect(self._on_download_progress)
        self.download_thread.downloaded.connect(self._on_download_finished)
        self.download_thread.error.connect(self._on_download_error)
        self.download_thread.finished.connect(self.resume_close)
        
        self.progress_dialog.canceled.connect(self._cancel_download)
        self.download_thread.start()

    def _on_download_progress(self, downloaded: int, total: int):
        """更新下载进度"""
        if total > 0 and not self.download_cancelled:
            percent = min(100, int(downloaded * 100 / total))
            self.progress_dialog.setValue(percent)
            self.progress_dialog.setLabelText(f"正在下载更新... {percent}%\n已下载: {downloaded // 1024}KB / {total // 1024}KB")

    def _on_download_finished(self, zip_path: str):
        """下载完成，应用更新"""
        self.progress_dialog.hide()

        try:
            if self.download_cancelled or self.close_requested:
                return
            self.updater.apply_update(zip_path)
            
            msg = QMessageBox(self)
            msg.setWindowTitle("更新完成")
            msg.setIcon(QMessageBox.Information)
            msg.setText("更新完成！需要重启程序生效。")
            msg.setInformativeText('点击"立即重启"将关闭并重新启动程序。')
            
            restart_btn = msg.addButton("立即重启", QMessageBox.AcceptRole)
            later_btn = msg.addButton("稍后重启", QMessageBox.RejectRole)
            
            msg.exec_()
            
            if msg.clickedButton() == restart_btn:
                self._restart_app()
        except Exception as e:
            QMessageBox.critical(self, "更新失败", f"应用更新时出错：\n{str(e)}")
        finally:
            try:
                os.unlink(zip_path)
            except OSError:
                pass

    def _on_download_error(self, error: str):
        """下载失败"""
        self.progress_dialog.hide()
        if not self.download_cancelled and not self.close_requested:
            QMessageBox.warning(self, "下载失败", f"下载更新失败：\n{error}\n\n请稍后重试。")

    def _cancel_download(self):
        self.download_cancelled = True
        if self.download_thread:
            self.download_thread.requestInterruption()

    def _restart_app(self):
        """重启应用程序"""
        import subprocess
        # 启动新进程
        subprocess.Popen([sys.executable] + sys.argv)
        # 关闭当前进程
        QApplication.quit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    # 设置应用程序图标（从 base64 加载）
    icon_data = base64.b64decode(ICON_BASE64)
    icon_pixmap = QtGui.QPixmap()
    icon_pixmap.loadFromData(icon_data)
    app.setWindowIcon(QtGui.QIcon(icon_pixmap))
    myWin = MainForm()
    myWin.show()
    sys.exit(app.exec_())
