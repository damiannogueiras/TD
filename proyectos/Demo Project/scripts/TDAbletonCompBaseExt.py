"""
Base class for TDAbleton Components.
"""
# malcolm
from distutils.version import LooseVersion
import os.path

TDF = op.TDModules.mod.TDFunctions
TDJ = op.TDModules.mod.TDJSON

LOMPARS = ['Track', 'Device', 'Chain1', 'Chain1device',
		   'Chain2', 'Chain2device', 'Chain3', 'Chain3device',
		   'Chain4', 'Chain4device', 'Parameter']

class TDAbletonCompBaseExt:
	"""
	TDAbletonBaseExt provides base functionality and utilities for working with
	the TDAbleton system.
	"""

	# region Main

	def __init__(self, ownerComp):
		self.ownerComp : containerCOMP = ownerComp
		self.lomParNames = LOMPARS
		self._deleting = False
		self._disconnecting = False

		# {(lomExpression, property, oscAddress, id):
	 	#	  {'setterID':setterIndex, 'outPar':outPar}...}
		self.Listeners = {}
		# {channelName: parName,...}
		self.AutoSyncChannels = {}
		# {parName: [par, channelName, setterIndex, lastAbletonVal or runObj],
		# 			...}
		self.OutPars = {}

		# used for parExec_outPars list of watched pars
		TDF.createProperty(self, 'OutParNames', value=set(), dependable='deep')
		# True if Comp is connected to Ableton
		TDF.createProperty(self, 'Connected', value=False, dependable=True,
						   									readOnly=True)
		# Info about currently selected LOM objects
		TDF.createProperty(self, 'FinalChainPar', value=None, readOnly=True,
						  										dependable=True)
		TDF.createProperty(self, 'FinalDevicePar', value=None, readOnly=True,
						   										dependable=True)
		TDF.createProperty(self, 'ListenersConfirmed', value=False,
						   					readOnly=False, dependable=True)
		# operators
		self.OSCInCHOP = ownerComp.op('abletonBase/oscin_outputs')
		self.OSCInDAT = ownerComp.op('abletonBase/oscin_info')
		self.OutCHOP = ownerComp.op('out1')
		# setup
		self.setTDAbletonComp()
		self.clearOSCScope()
		# utility functions
		self.getMenuLabel = self.TDAbletonComp.mod.Utils.getMenuLabel
		self.setMenuLabel = self.TDAbletonComp.mod.Utils.setMenuLabel
		self.validChannelName = self.TDAbletonComp.mod.Utils.validChannelName
		# self.sendOSC = self.TDAbletonComp.SendOSC
		run("op(" + str(self.ownerComp.id) +
						").ext.TDAbletonCompBaseExt.tryConnection() " \
						"if op(" + str(self.ownerComp.id) + ") else None",
				delayFrames=1, delayRef=op.TDResources)

	def __del__(self):
		self._deleting = True
		self.disconnect()

	def sendOSC(self, *args):
		if self.ownerComp.par.Connect.eval() or \
				self._deleting or self._disconnecting:
			self.TDAbletonComp.SendOSC(*args)

	def tryConnection(self):
		self.SongInfo = self.TDAbletonComp.SongInfo
		if self.ownerComp.par.Connect.eval():
			if self.TDAbletonComp.Connected:
				self.onAbletonNotify({'notificationType':'connected'})
			else:
				self.onAbletonNotify({'notificationType':'disconnected'})

	def setTDAbletonComp(self):
		try:
			self.TDAbletonComp = self.ownerComp.par.Tdabletoncomp.eval()
		except:
			self.TDAbletonComp = None
		if self.TDAbletonComp is None:
			errorMsg = \
		'\n###############################################################\n'\
		'\tThis component requires a tdAbletonPackage in your project.\n'\
		'\t(Press Help parameter on About Page for documentation)\n'\
		'###############################################################'
			self.SetError(errorMsg)
			raise Exception(errorMsg)
		# check version and set up update par
		try:
			if not self.ownerComp.par.Version.eval():
				self.ownerComp.par.Version = '0'
		except:
			pass
		if self.ownerComp.par.clone.eval():
			self.checkVersion()

	def checkVersion(self):
		masterVersion = self.ownerComp.par.clone.eval().par.Version.eval()
		self.ownerComp.par.Update.label = "Update To " + masterVersion
		self.ownerComp.par.Update.enable = True
		if masterVersion == self.ownerComp.par.Version.eval():
			error = ''
		else:
			error = 'Version does not match tdAbletonPackage. '\
					'Use Update on TDAbleton parameter page'
		# delay is a stupid hack so it doesn't get cleared
		run("if args[0].valid: args[0].SetError(args[1], label='TDAbleton Version Error')",
				self.ownerComp, error, delayFrames=5, delayRef=op.TDResources)

	def runRemoteCode(self, *args, **kwargs):
		self.TDAbletonComp.RunRemoteCode(*args, **kwargs)

	def RunRemoteCode(self, *args, **kwargs):
		self.TDAbletonComp.RunRemoteCode(*args, **kwargs)

	def requestRemoteData(self, code, callback, asRepr=False):
		"""
		Request data from Ableton Python Remote Script shell
		:param code: an evaluatable piece of Python code
		:param callback: the callback to call with return data as argument
		:param asRepr: return data will be formatted by repr()
		"""
		self.TDAbletonComp.RequestRemoteData(code, callback, asRepr)

	def addDevice(self, fileName, deviceName='', aParDict=''):
		"""
		Add a Max device from the TouchDesigner Remote Script folder

		:param fileName: the device file name
		:param deviceName: the device's new name ('' means no change)
		:param aParDict: changes to device parameters {<aPar name>: <value>...}
		"""
		lomParInfo = self.LOMParInfo(self.FinalChainPar)
		if not deviceName:
			deviceName = os.path.splitext(os.path.basename(fileName))[0]
		safeName = deviceName
		appendNum = 2
		while safeName in lomParInfo['lomInfo']['devices']:
			safeName = deviceName + '-' + str(appendNum)
			appendNum += 1
		self.TDAbletonComp.AddTDAMaxDevice(
			lomParInfo['lomExpression'],
			fileName,
			safeName,
			aParDict)
		# set up parameter to wait for device to be found
		devicePar = getattr(self.ownerComp.par, self.FinalDevicePar)
		if safeName + ' (Not Found)' not in devicePar.menuLabels:
			devicePar.menuLabels = [safeName + ' (Not Found)'] + \
								   devicePar.menuLabels
			devicePar.menuNames = ['Not_Found'] + devicePar.menuNames
			self.updateLOMParBinds(devicePar)

		devicePar.menuIndex = 0

	def SetError(self, error='', label='TDAbletonCompBase'):
		if error == '':
			self.ownerComp.clearScriptErrors(error=label + ':*')
		else:
			# print(self.ownerComp.path + ":", error)
			self.ownerComp.addScriptError(label + ": " + error)

	def Update(self):
		self.disconnect()
		self.TDAbletonComp.UpdateAbletonComps([self.ownerComp])

	def Sync(self, parName=None):
		"""
		Set outPar value to listener's chop channel.

		if listener is None (default), Sync all Listeners.
		"""
		if parName is not None:
			for listener, listenerInfo in self.Listeners.items():
				# check listeners for par
				if listenerInfo['outPar'].name == parName:
					listeners = [(listener, listenerInfo)]
		else:
			listeners = self.Listeners.items()
		for listener, listenerInfo in listeners:
			if listenerInfo['outPar'] is not None:
				if (listenerInfo['outPar'].mode in
									(ParMode.CONSTANT, ParMode.BIND)) and \
							self.OSCInCHOP.chan(listener[2][1:]) is not None:
					listenerInfo['outPar'].val = \
									self.OSCInCHOP.chan(listener[2][1:]).eval()

	def ChanNameStripped(self, name, numSegments=None):
		"""
		Strip initial segments in same way that "Strip CHOP Prefix Segments"
			parameter does. REMOVES INITIAL SLASH

		:param name: channel name you want to strip
		:param numSegments: number of segments to strip. Defaults to value of
				Strip CHOP Prefix Segments parameter
		:return: stripped channel name
		"""
		if numSegments is None:
			numSegments = self.ownerComp.par.Stripchopprefixsegments
		return '/'.join(name.split('/')[numSegments + 1:])

	# endregion

	# region Listeners and Connectors

	def addListener(self, listener, outPar=None, parMin=None, parMax=None,
													useBaseOSC=True):
		"""
		Add a listener.

		:param listener: (lomExpression, property, returnAddress, id,
							extra=None).
							Extra is space separated special instructions:
								'noinit' = prevent initial value send
								'str_for_value' = add str listener for
									parameters (returnAddress + '/str')
		:param outPar: outgoing parameter for setting listener object
		:param parMin: outPar minimum value
		:param parMax: outPar maximum value
		:return:
		"""
		# debug('add', listener)
		# print(project.pythonStack())
		if self.TDAbletonComp.Connected:
			self._Connected.val = True
		self.Listeners[listener] = {'setterIndex':None if useBaseOSC else -1,
									'strippedChannel':
											self.strippedChannel(listener[2])}
		self.setOutPar(listener, outPar, parMin, parMax)

		# set up OSC ins
#		self.OSCInCHOP.par.active = True
#		self.OSCInDAT.par.active = True
		if useBaseOSC:
			self._addListenerToOSCScope(listener)
			self.ListenersConfirmed = False
		# self.sendOSC('/listener/add', listener)
		run("args[0].sendOSC('/listener/add', args[1])", self, listener,
			delayFrames=2)

	def clearOSCScope(self):
		self.OSCInCHOP.par.oscaddressscope.val = ''
		self.OSCInDAT.par.addscope.val = ''

	def _addListenerToOSCScope(self, listener, add=True):
		if self._deleting:
			return
		forChop = listener[2]
		forDat = '/listener' + listener[2] + '/*'
		chopScope = self.OSCInCHOP.par.oscaddressscope.val
		datScope = self.OSCInDAT.par.addscope.val
		if add:
			if not forChop in chopScope:
				self.OSCInCHOP.par.oscaddressscope.val = \
													chopScope + ' ' + forChop
			if not forDat in datScope:
				self.OSCInDAT.par.addscope.val = \
													datScope + ' ' + forDat
		else:
			self.OSCInCHOP.par.oscaddressscope.val = \
						' '.join([s for s in chopScope.split() if s != forChop])
			self.OSCInDAT.par.addscope.val = \
						' '.join([s for s in datScope.split() if s != forDat])

	def _removeListenerFromOSCScope(self, listener):
		self._addListenerToOSCScope(listener, False)

	def refreshOSCScopes(self):
		self.clearOSCScope()
		for listener in self.Listeners.keys():
			self._addListenerToOSCScope(listener)

	def setOutPar(self, listener, outPar=None, parMin=None, parMax=None):
		"""
		Set a listener's outPar settings.

		:param listener: (lomExpression, property, returnAddress, id)
		:param outPar: outgoing parameter for setting listener object
		:param parMin: outPar minimum value
		:param parMax: outPar maximum value
		:return:
		"""
		listenerInfo = self.Listeners[listener]
		listenerInfo['outPar'] = outPar
		channel = self.strippedChannel(listener[2])
		if outPar is not None:
			self.AutoSyncChannels[channel] = outPar.name

			# set min/max of our send parameter
			if parMin is not None:
				outPar.normMin = outPar.min = parMin
				outPar.clampMin = True
			# else:
			# 	outPar.normMin = outPar.min = 0
			# 	outPar.clampMin = False
			if parMax is not None:	
				outPar.normMax = outPar.max = parMax
				outPar.clampMax = True
			# else:
			# 	outPar.normMax = outPar.max = 127
			# 	outPar.clampMax = False
		else:
			if channel in self.AutoSyncChannels:
				del self.AutoSyncChannels[listener[2][1:]]

	def removeListener(self, listener):
		if self.TDAbletonComp.Connected:
			self.sendOSC('/listener/remove', listener)

		if listener in self.Listeners:
			if self.Listeners[listener]['outPar'] is not None:
				try:
					outParName = self.Listeners[listener]['outPar'].name
				except:
					return # invalid par. Comp being deleted
				else:
					if outParName in self.OutPars:
						try:
							# in case we're waiting to restore
							self.OutPars[outParName][2].kill()
						except:
							pass
						del self.OutPars[outParName]
						self.OutParNames.discard(outParName)
			if self.Listeners[listener]['strippedChannel'] \
													in self.AutoSyncChannels:
				del self.AutoSyncChannels[
								self.Listeners[listener]['strippedChannel']]
			del self.Listeners[listener]
		self._removeListenerFromOSCScope(listener)
		if not self.Listeners:
			self.disconnect()

	def disconnect(self):
		self._Connected.val = False
		# if self.OSCInCHOP:
		# 	self.OSCInCHOP.par.active = False
			# self.OSCInCHOP.par.resetpulse.pulse()
		# if self.OSCInDAT:
		# 	self.OSCInDAT.par.active = False
			# self.OSCInDAT.par.clear.pulse()
		self.OutPars.clear()
		self.OutParNames.clear()
		self.removeAllListeners()
		self.ListenersConfirmed = True
		if not self._deleting:
			self.checkLOMParErrors(disconnect=False)
		run("args[0]._disconnecting = False", self, delayFrames=1)

	def removeAllListeners(self):
		for listener in list(self.Listeners.keys()):
			self.removeListener(listener)

	def Reconnect(self):
		self.startConnection()

	def setupListeners(self):
		"""
		Set up all listeners used by this Component. Will be called
		automatically at appropriate times by the TDAbleton system. You will
		generally want to call the base version at the beginning of your
		overriding method.
		"""
		self.clearOSCIn()
		self.disconnect()

	def strippedChannel(self, channelName):
		# return channel after adjusted for stripped segments
		return '/'.join(channelName.split('/')
							[1 + self.ownerComp.par.Stripchopprefixsegments:])

	def MaxTrackID(self, trackInfo=None):
		"""
		Get the OSC max track ID (used before name) for the given trackInfo.
		Track IDs look like: t#-regular track, tr#-return track, tm-master

		:param trackInfo: SongInfo track dictionary. None uses this device's
							Track parameter
		:return: track ID or None if no info
		"""
		if trackInfo is None:
			trackInfo = self.LOMParInfo('Track')['lomInfo']
		if not trackInfo:
			return None
		if trackInfo['expression'].startswith('tracks'):
			return 't' + str(trackInfo['index'])
		elif trackInfo['expression'].startswith('return'):
			return 'tr' + str(trackInfo['index'])
		else:
			return 'tm'

	# endregion

	# region Live Object Model parameters

	def updateLOMPars(self, level='Song', setupListeners=True):
		"""
		Update Live Object Model parameter menus. This is called whenever LOM
		changes or a LOMPar value changes.

		level can be 'Song', 'Track', 'Device', or 'Parameter' to indicate what
			level has changed.

		Call setupListeners() when done if setupListeners is True
		"""
		currDevice = 'None'
		notFound = False
		levelIndex = -1 if level == 'Song' else self.lomParNames.index(level) \
												- 1
		validDevice = 'None'
		# track is treated like a chain for this purpose
		chainInfo = self.SongInfo['tracks']
		chainPar = getattr(self.ownerComp.par, 'Track', None)
		if chainPar is not None:
			chainPar.enable = True	
		# Traverse track/device/chain etc.
		while chainPar is not None:
			if chainPar.enable or chainPar.name == 'Track':
				self._FinalChainPar.val = chainPar.name
				#self._FinalDevicePar.val = None
			chainIndex = self.lomParNames.index(chainPar.name)
			if levelIndex < chainIndex:
				currChain = self.updateLOMPar(chainPar, chainInfo)
			else:
				currChain = self.getMenuLabel(chainPar)			
			# Device
			deviceIndex = chainIndex + 1
			devicePar = getattr(self.ownerComp.par,
								self.lomParNames[deviceIndex], None)
			if devicePar is not None:
				if levelIndex < deviceIndex:
					if chainPar.eval() == 'Not_Found' or notFound:
						deviceInfo = None
						devicePar.enable = False
						notFound = True
					elif currChain == 'None' or currChain is None:
						deviceInfo = None
						# if devicePar.mode in (ParMode.CONSTANT, ParMode.BIND):
						# 	devicePar.val = 'None'
						devicePar.enable = False
					else:
						devicePar.enable = True
						deviceInfo = chainInfo[currChain]['devices']
						validDevice = 'None'
					currDevice = self.updateLOMPar(devicePar, deviceInfo)
				else:
					if currChain == 'None':
						currDevice = 'None'
						# if devicePar.mode in (ParMode.CONSTANT, ParMode.BIND):
						# 	devicePar.val = 'None'
						deviceInfo = None
					else:
						currDevice = self.getMenuLabel(devicePar)
						deviceInfo = chainInfo[currChain]['devices']
				if devicePar.enable or devicePar.name == 'Device':
					self._FinalDevicePar.val = devicePar.name
					# self._FinalChainPar.val = None
				if devicePar.enable and currDevice != 'None':
					validDevice = currDevice
					validDevicePar = devicePar
					validDeviceInfo = deviceInfo
				# Chains
				chainIndex = deviceIndex + 1
				if self.lomParNames[chainIndex] == 'Parameter':# \
								#or deviceInfo and not deviceInfo['chainType']:
					# end of chains
					chainPar = None
				else:
					chainPar = getattr(self.ownerComp.par,
									   self.lomParNames[chainIndex], None)
				if chainPar:
					if devicePar.eval() == 'Not_Found' or notFound:
						chainInfo = None
						chainPar.enable = False
						notFound = True
					elif currDevice == 'None' or currDevice is None \
									or not deviceInfo[currDevice]['chainType']:
						chainInfo = None
						# if chainPar.mode in (ParMode.CONSTANT, ParMode.BIND):
						# 	chainPar.val = 'None'
						chainPar.enable = False
					else:
						chainInfo = deviceInfo[currDevice]['chains']
						chainPar.enable = True
			else:
				chainPar = None
		aParPar = getattr(self.ownerComp.par, 'Parameter', None)  # Parameter
		if aParPar is not None:
			if validDevice == 'None' or validDevicePar.eval() == 'Not_Found':
				aParInfo = None
				aParPar.enable = False
			else:
				aParPar.enable = True
				aParInfo = validDeviceInfo[validDevice]['aPars']
			if levelIndex < self.lomParNames.index('Parameter'):
				self.updateLOMPar(aParPar, aParInfo)
		if setupListeners and self.ownerComp.par.Connect.eval():
			self.setupListeners()
		self.checkLOMParErrors()

	def updateLOMPar(self, lomPar, lomInfo):
		"""
		Updates a Live Object Model parameter
		lomPar is the parameter
		lomInfo is the associated dictionary from self.SongInfo

		 menuLabel is LO.name,
		 menuName is LO pointer or
		 	'None' if None
		 	'Not_Found' if  not found

		 if lomInfo is None, set val to 'None' with no other menu options
		 if lomPar is disabled, just return None
		"""
		# no info dict
		if not lomPar.enable:
			return None			
		if lomInfo is None:
			menuNames = ['None']
			menuLabels = ['None']
			currVal = 'None'
		else:
			# create menu from info dict
			infoList = list(lomInfo.values())
			menuLabels = ['None'] + [info['name'] for info in infoList]
			menuNames = ['None'] + [info['ptr'] for info in infoList]
			currVal = 'None'
			# try to set value
			try:
				currVal = self.getMenuLabel(lomPar)\
											if lomPar is not None else None
			except:
				if lomPar.mode in (ParMode.CONSTANT, ParMode.BIND):
					currVal = 'None'
			# chop off " (Not Found)" if this is a not found entry
			try:
				if lomPar.eval() == 'Not_Found' \
										and currVal.endswith(' (Not Found)'):
					currVal = currVal[:-12]
				if currVal not in menuLabels:
					if lomPar.name == 'Track' and \
						lomPar.eval() != 'Not_Found' and lomPar.eval() in \
								self.TDAbletonComp.SongInfoByPtr['tracks'].keys():
						currVal = self.TDAbletonComp.SongInfoByPtr['tracks']\
												[lomPar.eval()]['name']
					elif lomPar.name == 'Track' \
							and lomPar.eval() == '# Master Track #'\
							and '# Main Track #' in \
								self.TDAbletonComp.SongInfoByPtr['tracks']:
						currVal = '# Main Track #'
					elif lomPar.name == 'Track' \
							and lomPar.eval() == '# Main Track #'\
							and '# Master Track #' in \
								self.TDAbletonComp.SongInfoByPtr['tracks']:
						currVal = '# Master Track #'
					elif lomPar.mode in (ParMode.CONSTANT, ParMode.BIND):
						currVal += ' (Not Found)'
						menuLabels.insert(0, currVal)
						menuNames.insert(0, 'Not_Found')
			except:
				pass
		lomPar.menuNames = menuNames
		lomPar.menuLabels = menuLabels		

		topMaster = TDF.bindChain(lomPar, parsOnly=True)[-1]
		topMaster.menuNames = menuNames
		topMaster.menuLabels = menuLabels
		if lomPar.mode in (ParMode.CONSTANT, ParMode.BIND):
			self.setMenuLabel(lomPar, currVal)
		if topMaster.mode in (ParMode.CONSTANT, ParMode.BIND):
			self.setMenuLabel(topMaster, currVal)
		return currVal

	def checkLOMParErrors(self, clear=True, disconnect=True, parNames=None):
		"""
		Check self.lomParNames for errors... If any are set to Not Found, raise
		Error. If any are not set to Not Found, but have a Not Found option,
		remove the Not Found option.

		clear: clear current errors first
		disconnect: disconnect if error
		parNames: list of parNames to check, if None check all standard LOM pars
		"""
		if clear:
			self.SetError('')
		if parNames is None:
			parNames = self.lomParNames
		if not self.TDAbletonComp.Connected or \
										not self.ownerComp.par.Connect.eval():
			return
		for lomParName in parNames:
			par = getattr(self.ownerComp.par, lomParName, None)
			try:
				par.eval()
			except:
				return
			if par is not None:
				if par.eval() == 'Not_Found':
					self.SetError(par.label + ": " + self.getMenuLabel(par))
					if disconnect:
						self.disconnect()
				elif 'Not_Found' in par.menuNames and \
							not par.eval() == 'Not_Found':
					val = par.eval()
					index = par.menuNames.index('Not_Found')
					menuLabels = par.menuLabels
					menuNames = par.menuNames
					menuLabels.pop(index)
					menuNames.pop(index)
					par.menuNames = menuNames
					par.menuLabels = menuLabels
					self.updateLOMParBinds(par)
					if par.mode in (ParMode.CONSTANT, ParMode.BIND):
						par.val = val

	def LOMParInfo(self, lomParName):
		"""
		Return infoDict for the LOM object selected in the given par.
		infoDict: { 'lomInfo': SongInfo entry for LOM object,
					'lomExpression': TDA Python expression to object
					'returnAddress': Standard address for OSC replies from TDA
					 }
		 	returns None if no such parameter
		 	returns 0 if parameter is disabled
		 	returns False if not found object is selected in menu
		 	returns {} if 'None' is selected in menu
		"""
		if lomParName is None or not hasattr(self.ownerComp.par, lomParName):
			return None
		lomPar = getattr(self.ownerComp.par, lomParName)
		if not lomPar.enable:
			return 0
		val = lomPar.eval()
		if val == 'Not_Found':
			return False
		elif val == 'None':
			return {}
		else:
			lomExpression = 'SONG'
			returnAddress = '/song'
			infoDict = self.SongInfo['tracks']
			# step through lomPars to create info
			if lomParName == 'Parameter':
				steps = self.lomParNames[:
							self.lomParNames.index(self.FinalDevicePar) + 1]
			else:
				steps = self.lomParNames[:self.lomParNames.index(lomParName)+1]
			for stepName in steps:
				stepPar = getattr(self.ownerComp.par, stepName)
				stepDict = infoDict[self.getMenuLabel(stepPar)]
				lomExpression += '.' + stepDict['expression']
				returnAddress += '/' + stepDict['name']
				if 'chains' in stepDict:
					infoDict = stepDict['chains']
				else:
					infoDict = stepDict['devices']
			if lomParName == 'Parameter':
				stepDict = stepDict['aPars'][self.getMenuLabel(lomPar)]
				lomExpression += '.' + stepDict['expression']
				returnAddress += '/' + stepDict['name']
			returnAddress = self.validChannelName(returnAddress)
			return {'lomInfo': stepDict,
					'lomExpression': lomExpression,
					'returnAddress': returnAddress}

	def mapPtrToPars(self, livePtr):
		livePtr = int(livePtr)
		if livePtr == -1:
			op.TDResources.op('popDialog').Open("Select a parameter in Live "
												"then try again",
												"No parameter selected",
												buttons=['OK'])
			return
		info = self.TDAbletonComp.ObjectInfoByPtr[int(livePtr)]['byPtr']
		hierarchy = []
		while info is not None and 'parentInfo' in info:
			hierarchy.insert(0, info)
			info = info['parentInfo']
		if len(hierarchy) > 1 and 'aPars' in hierarchy[-2] \
							and hierarchy[-1]['name'] in hierarchy[-2]['aPars']:
			parameter = hierarchy.pop(-1)
			if not hasattr(self.ownerComp.par, 'Parameter'):
				raise Exception(parent.ownerComp.path +
					" does not have the necessary Live "
					"Object Model parameters to map to the selected "
					"parameter.")
				return
		else:
			parameter = None
		for parName in self.lomParNames[:len(hierarchy)]:
			if not hasattr(self.ownerComp.par, parName):
				raise Exception(parent.ownerComp.path +
					" does not have the necessary Live "
					"Object Model parameters to map to the selected "
					"object.")
				return
		for parName in self.lomParNames:
			if hasattr(self.ownerComp.par, parName):
				self.setMenuLabel(getattr(self.ownerComp.par, parName), 'None')
		for i, parName in enumerate(self.lomParNames[:len(hierarchy)]):
			self.setMenuLabel(getattr(self.ownerComp.par, parName),
							  hierarchy[i]['name'])
			self.updateLOMPars(setupListeners=False)
		if parameter:
			self.setMenuLabel(self.ownerComp.par.Parameter, parameter['name'])

	# endregion

	# region Callbacks

	def onAbletonNotify(self, info):
		"""
		Callback from tdAbleton.
		info contains notificationType key and any other necessary info.
		"""
		notificationType = info['notificationType']
		if notificationType in ['songInfo', 'connected']:
			if info['notificationType'] == 'connected':
				self.OSCInCHOP.par.port = self.TDAbletonComp.par.Inport.eval()
				self.OSCInDAT.par.port = self.TDAbletonComp.par.Inport.eval()
				self.disconnect()
			self.SongInfo = self.TDAbletonComp.SongInfo
			for name in self.lomParNames:
				self.updateLOMParBinds(name, True)
			self.updateLOMPars()
		elif notificationType == 'disconnected':
			for name in self.lomParNames:
				self.updateLOMParBinds(name, False)
			self.disconnect()
		elif notificationType == 'lomNameChanged':
			for lomParName in self.lomParNames:
				lomPar = getattr(self.ownerComp.par, lomParName, None)
				if lomPar is not None:
					self.onLOMNameChanged(info, lomPar)
		elif notificationType == 'tdAbletonVersionChange':
			self.ownerComp.par.Version = info['version']
			self.ownerComp.par.Version.expr = ''
		elif notificationType == 'reinit':
			self.setTDAbletonComp()

	def onLOMNameChanged(self, info, lomPar):
		"""
		Do menu fixing for a LOM Par when LOM object name is changed.

		info: info about the changed LOM object. Must contain at least the ptr
				and the menu name to be used
		lomPar: par to check
		"""
		ptr = str(info['ptr'])
		if ptr in lomPar.menuNames:
			menuIndex = lomPar.menuNames.index(ptr)
			menuLabels = lomPar.menuLabels
			menuLabels[menuIndex] = info['name']
			lomPar.menuLabels = menuLabels
			self.updateLOMParBinds(lomPar)
			if lomPar.eval() == 'Not_Found' and \
							self.getMenuLabel(lomPar)[:-12] == info['name']:
				self.updateLOMPars()
			elif menuIndex == lomPar.menuIndex and \
					self.ownerComp.par.Connect.eval():
				self.setupListeners()

	def onReceiveOSCInfo(self, dat, rowIndex, message, msgBytes, timeStamp,
														address, args, peer):
		"""
		Got /info OSC message
		"""
		if address.endswith('/setterIndex'):
			# args: setterIndex, lomExpression, property, returnAddress, id,
			# 		extra
			key = tuple(args[1:6]) if args[5] else tuple(args[1:5])
			if key in self.Listeners:
				listener = self.Listeners[key]
				# if listener['setterIndex'] is not None:
				# 	debug('repeat set setterIndex', self.ownerComp.path)
				listener['setterIndex'] = args[0]
				if all([l['setterIndex'] is not None
											for l in self.Listeners.values()]):
					self.ListenersConfirmed = True
				# debug('setterIndex', listener)
				outPar = listener['outPar']
				channel = self.strippedChannel(key[2])
				if outPar is not None:
					# alter channel to adjust for stripsegments
					par = getattr(self.ownerComp.par, outPar.name)
					self.OutPars[outPar.name] = [
							par,
							channel,
							args[0], # setterIndex
							None # last ableton value or restoreAutoSync runObj
							]
					self.OutParNames.add(listener['outPar'].name)
					run("args[0].onOutputsChannelChange(args[1]," 
							"args[0].OSCInCHOP[args[1]]) "
						"if args[0].OSCInCHOP[args[1]] is not None else None",
						self, channel, delayFrames=1, delayRef=op.TDResources)
				else:
					run("args[0].onOutputsChannelInit(args[1]," 
							"args[0].OSCInCHOP[args[1]]) "
						"if args[0].OSCInCHOP[args[1]] is not None else None",
						self, channel, delayFrames=1, delayRef=op.TDResources)



	def onOutParChange(self, par):
		"""
		An 'outPar' value changed. Send it to the appropriate setter.
		"""
		outParInfo = self.OutPars[par.name]
		try:
			val = float(par.eval())
		except:
			val = float(par.menuIndex)
		if val != outParInfo[3] and outParInfo[2] != -1:
			self.sendOSC('/listener/set', [outParInfo[2], val])
			# turn off autoSync for one second
			if outParInfo[1] in self.AutoSyncChannels:
				del self.AutoSyncChannels[outParInfo[1]]
				outParInfo[3] = run("op(" + str(self.ownerComp.id) +
								").ext.TDAbletonCompBaseExt.restoreAutoSync('"
								+ par.name + "')",
								delayMilliSeconds=1000, delayRef=op.TDResources)
			else:
				if outParInfo[3] is not None:
					outParInfo[3].remainingMilliseconds = 1000

	def restoreAutoSync(self, outParName):
		if outParName in self.OutPars:
			outParInfo = self.OutPars[outParName]
			self.AutoSyncChannels[outParInfo[1]] = outParName
			if outParInfo[0].mode in (ParMode.CONSTANT, ParMode.BIND):
				outParInfo[0].val = self.OSCInCHOP[outParInfo[1]].eval()
			outParInfo[3] = outParInfo[0].eval()

	def setListener(self, listenerKey, val, ignoreErrors=False):
		listener = self.Listeners[listenerKey]
		try:
			if listener['setterIndex'] >= 0:
				self.sendOSC('/listener/set', [listener['setterIndex'], val])
		except:
			if ignoreErrors:
				pass
			else:
				raise Exception('Setter index not found for listener: ' 
														+ str(listenerKey))

	def onOutputsChannelInit(self, channel, value):
		"""
		Only for channels without outPars.
		"""
		pass

	def onOutputsChannelChange(self, channel, value):
		"""
		An OSC output channel has changed.
		"""
		try:
			outParInfo = self.OutPars[self.AutoSyncChannels[channel]]
			if outParInfo[0].mode not in (ParMode.EXPRESSION, ParMode.EXPORT):
				outParInfo[3] = value
				outParInfo[0].val = value
		except:
			pass

	def clearOSCIn(self):
		self.OSCInCHOP.par.resetpulse.pulse()

	def onParValueChange(self, par, val, prev):
		if par.name in self.lomParNames:
			self.clearOSCIn()
			self.updateLOMPars(par.name)
			self.checkLOMParErrors()
			# if self.Connected:
			# 	self.clearOSCIn()
		elif par.name == 'Tdabletoncomp':
			self.setTDAbletonComp()
		elif par.name == 'Autosync':
			if par.eval():
				if hasattr(self.ownerComp.par, 'Sync'):
					self.ownerComp.par.Sync.enable = False
				self.Sync()
			else:
				if hasattr(self.ownerComp.par, 'Sync'):
					self.ownerComp.par.Sync.enable = True
		elif par.name in ['Stripchopprefixsegments', 'Timesliceoscchops'] \
				or (par.name == 'Sendonly' and not par.eval()):
			self.clearOSCIn()
			if self.ownerComp.par.Connect:
				self.setupListeners()
		elif par.name == 'Connect':
			if par.eval():
				self._disconnecting = False
				self.tryConnection()
			else:
				self._disconnecting = True
				self.disconnect()


	def onParPulse(self, par):
		if par.name == 'Update':
			self.Update()
		elif par.name == 'Sync':
			self.Sync()
		elif par.name == 'Helppage':
			ui.viewFile('https://docs.derivative.ca/'
						'index.php?title=TDAbleton_System_Components')
		elif par.name == 'Clearchop':
			self.clearOSCIn()
			if self.ownerComp.par.Connect:
				self.setupListeners()
		# elif par.name == 'Promotenavigationpars':
		# 	self.promoteNavigationPars()

	def updateLOMParBinds(self, par, enable=None):
		if isinstance(par, str):
			try:
				lomPar = getattr(self.ownerComp.par, par)
			except:
				return
		else:
			lomPar = par
		if enable is None:
			enable = lomPar.enable

		bindChain = TDF.bindChain(lomPar, parsOnly=True)

		# recursive function to get all references too
		done = set()
		def updateBindReferences(targetPar):
			if targetPar in done:
				return
			done.add(targetPar)
			try:
				targetPar.enable = enable
				targetPar.menuNames = lomPar.menuNames
				targetPar.menuLabels = lomPar.menuLabels
			except:
				# builtin parameter or some other nonsense
				pass
			for bindRef in targetPar.bindReferences:
				if isinstance(bindRef, Par):
					updateBindReferences(bindRef)

		updateBindReferences(bindChain[-1])

	# endregion

	# region Utilities
	@staticmethod
	def ConvertIntToRGB(i):
		return(((i & 0xFF0000) >> 16) / 255,
				((i & 0x00FF00) >> 8) / 255,
				(i & 0x0000FF) / 255)

	@staticmethod
	def ConvertRGBToInt(r, g, b):
		return int(b * 255) + \
			 (int(g * 255) << 8) + \
			 (int(r * 255) << 16)
	# endregion

	pass