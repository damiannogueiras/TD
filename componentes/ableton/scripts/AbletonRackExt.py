# AbletonRackExt

from copy import deepcopy

TDF = op.TDModules.mod.TDFunctions
TDAbletonCompBaseExt = \
	mod('abletonBase/TDAbletonCompBaseExt').TDAbletonCompBaseExt


class AbletonRackExt(TDAbletonCompBaseExt):
	"""
	AbletonLevelExt works with TDA_Level Max Device to get audio level data
	"""

	def __init__(self, ownerComp):
		self.OSCDeviceInCHOP = ownerComp.op('oscin_device')
		self.OSCControlsInDAT = ownerComp.op('oscin_controls')
		self.OSCMacrosSendCHOP = ownerComp.op('macroSends')
		self.ChanNameCHOP = ownerComp.op('chanNames')
		self.InOutIndexes = []
		self.deviceChannel = None
		self.rackName = None
		self.deviceName = None
		self.isRackSet = False
		self.oscDeviceInfo = None
		# can be multiple devices
		TDF.createProperty(self, 'SendDevices', {}, dependable=True)
		TDF.createProperty(self, 'MacroOSCSendAddresses', [], dependable='deep')
		TDAbletonCompBaseExt.__init__(self, ownerComp)

		# list of device parameters to track, by Ableton device par index:
		# 	['TD par name', 'osc_channel_par_name'] or ['name'] or None to skip
		self.devicePars = [['Deviceon', 'Device_On']]
		# info about the rack types. {rack device name: pulse parameter}
		self.midiRackInfo = {'TDA_Instrument_Rack': ownerComp.par.Addir,
							 'TDA_MIDI_Effect_Rack': ownerComp.par.Addmer}
		self.audioRackInfo = {'TDA_Audio_Effect_Rack': ownerComp.par.Addaer}
		self.rackInfo = {}
		self.rackInfo.update(self.midiRackInfo)
		self.rackInfo.update(self.audioRackInfo)
		self.oscDevicePars = [ownerComp.par.Macrososconly,
							  ownerComp.par.Oscinputchop,
							  ownerComp.par.Reorder,
							  ownerComp.par.Stripdeviceprefixsegments]
		self.addRackPars = [ownerComp.par.Addaer, ownerComp.par.Addir,
							ownerComp.par.Addmer]

		run('op(' + str(self.ownerComp.id) + \
				').ext.TDAbletonCompBaseExt.checkDeviceEnable()'\
				' if op(' + str(self.ownerComp.id) + ')	else None',
			delayFrames=1, delayRef=op.TDResources)

	def updateLOMPar(self, lomPar, lomInfo):
		"""
		Apply filters to base method.
		Device will be filtered for TDA_Level M4L devices only

		Base method:
		Updates a Live Object Model parameter (Track, Device, Parameter)
		lomPar is the parameter
		lomInfo is the associated dictionary from self.SongInfo

		 menuLabel is LO.name, menuName is LO pointer or
		 	'None' if None
		 	'Not_Found' if  not found
		 if lomInfo is None, set val to 'None' with no other menu options
		"""
		# only include rack devices (not drum pads)

		if lomInfo and (lomPar.name == 'Device'
						or lomPar.name.endswith('device')):
			newLOMInfo = dict()
			for deviceInfo in lomInfo.values():
				if deviceInfo['chainType'] == 'chains':
					newLOMInfo[deviceInfo['name']] = deviceInfo
			# use first available device if current value not found
			label = self.getMenuLabel(lomPar)
			if label.endswith(' (Not Found)'):
				label = label[:-12]
			# if newLOMInfo and (label not in newLOMInfo):
			# 	# hack the valid device name into menu
			# 	labels = lomPar.menuLabels
			# 	labels[lomPar.menuIndex] = list(newLOMInfo.keys())[0]
			# 	lomPar.menuLabels = labels
		else:
			newLOMInfo = lomInfo
		return TDAbletonCompBaseExt.updateLOMPar(self, lomPar, newLOMInfo)

	@property
	def deviceInfo(self):
		"""
		device par info
		:return: par info or None if invalid device or no device chosen.
		"""
		deviceInfo = self.LOMParInfo(self.FinalDevicePar)
		if deviceInfo and deviceInfo['lomInfo']['chainType'] == 'chains':
			return deviceInfo
		else:
			return None

	def setupListeners(self):
		self.isRackSet = False
		self.OSCControlsInDAT.par.active = False
		self.InOutIndexes = []
		self.MacroOSCSendAddresses = []
		self.deviceChannel = None
		TDAbletonCompBaseExt.setupListeners(self)
		oldMacroLabels = []
		# default a bunch of stuff to off, turn it on later if it's valid
		for macroNum in range(1, 17):
			par = getattr(self.ownerComp.par, 'Macro' + str(macroNum))
			oldMacroLabels.append(par.label)
			par.label = 'Macro' + str(macroNum)
			par.enable = False
			par = getattr(self.ownerComp.par, 'Macroosc' + str(macroNum))
			par.enable = False
		for par in self.rackInfo.values():
			par.enable = False
		for par in self.oscDevicePars:
			par.enable = False
		# turn on add rack buttons if we're on a track
		if self.FinalChainPar == 'Track' \
				and self.LOMParInfo(self.FinalChainPar):
			for par in self.audioRackInfo.values():
				par.enable = True
			if self.LOMParInfo(self.FinalChainPar)['lomInfo']['hasMIDIInput']:
				for par in self.midiRackInfo.values():
					par.enable = True

		# check if we have a valid device using deviceInfo property above
		deviceInfo = self.deviceInfo
		if deviceInfo is None:
			self.onDeviceInvalid()
			return

		self.SendDevices.clear()
		self._SendDevices.modified()
		self.isRackSet = True

		# set device networking for all devices in Rack
		rackInfo = deviceInfo['lomInfo']
		maxTrackID = self.MaxTrackID()
		deviceLomExpression = deviceInfo['lomExpression']
		returnAddressBase = deviceInfo['returnAddress']
		self.oscDeviceInfo = None
		sendDeviceExpr = None
		oscAddressScopes = []

		if rackInfo['chains']:
			chainInfo = next(iter(rackInfo['chains'].values()))
			if chainInfo['hasMIDIOutput']:
				deviceName = 'TDA_Rack_MIDI_OSC'
			else:
				deviceName = 'TDA_Rack_OSC'
			for chain in rackInfo['chains'].values():
				if self.SendDevices:
					break
				for chainDeviceName, device in chain['devices'].items():
					if 'ID_' + deviceName in device['aPars']:
						self.oscDeviceInfo = device
						sendDeviceExpr = deviceLomExpression + '.' + \
										 chain['expression'] + '.' + \
										 device['expression']
						self.SendDevices[sendDeviceExpr] = self.oscDeviceInfo
						break

			for expression, device in self.SendDevices.items():
				# device channel name
				self.deviceChannel = \
					'/rack/' + maxTrackID + '/' + rackInfo['name']
				oscAddressScopes.append(self.deviceChannel + '/*')
				self.sendOSC('/tda/command', ['setDeviceNetworking',
											  expression])

		if self.oscDeviceInfo and ' ' in deviceInfo['lomInfo']['name']:
			self.SetError(
					"TDAbleton Rack Devices with OSC send/receive"\
							" can't have spaces in their names",
					label='TDA Rack name')
			self.oscDeviceInfo = None
		else:
			self.SetError('', label='TDA Rack name')

		# other info from device
		ownerId = self.ownerComp.id
		# Parameters 
		for aParNum, info in enumerate(self.devicePars[:1]):
			if info is None:
				continue
			if len(info) == 1:
				info.append(info[0])
			par = getattr(self.ownerComp.par, info[0])
			par.enable = True
			returnAddress = returnAddressBase + '/' + info[1] + '/value'
			listener = (deviceLomExpression + '.parameters['
						+ str(aParNum) + ']', 'value', returnAddress,
						ownerId)
			self.addListener(listener, par)

		# variations
		listener = (deviceLomExpression, 'variation_count', 
					returnAddressBase + '/variation_count', ownerId)
		self.addListener(listener)

		#macros
		macroAPars = list(rackInfo['aPars'].keys())
		# we have to search for indexes because names can change
		macroPars = []
		for aParName in macroAPars:
			macroPar = rackInfo['aPars'][aParName]
			if 0 < macroPar['index'] < 17:
				macroPars.append(macroPar)
		# macro controls
		channelNames = [''] * 16
		for macroPar in macroPars:
			index = str(macroPar['index'])
			par = getattr(self.ownerComp.par, 'Macro' + index)
			par.label = macroPar['name']
			self.updateMacroBinds(par,
									oldMacroLabels[macroPar['index'] - 1])
			channelNames[macroPar['index'] - 1] = macroPar['name']
			par.readOnly = False
			if not self.ownerComp.par.Macrososconly:
				par.enable = True
				# value listener
				lomExpression = deviceLomExpression + '.' \
								+ macroPar['expression']
				valueAddress = returnAddressBase + '/' + \
								self.validChannelName(macroPar['name']) \
								+ '/value'
				listener = (lomExpression, 'value',
							valueAddress, ownerId)
				self.addListener(listener, par, macroPar['min'],
									macroPar['max'])
			else:
				par.enable = False		

		# name
		self.ownerComp.par.Devicename.enable = True
		self.ownerComp.par.Devicename = self.getMenuLabel(
						getattr(self.ownerComp.par, self.FinalDevicePar))

		#IF WE HAVE AN OSC DEVICE IN THE RACK
		if self.oscDeviceInfo:
			self.OSCDeviceInCHOP.par.oscaddressscope = \
												' '.join(oscAddressScopes)
			self.ChanNameCHOP.par.Channelnames = ' '.join(
				[self.ChanNameStripped(self.deviceChannel + '/' +
									   self.validChannelName(name),
									   self.ownerComp.par
									   .Stripdeviceprefixsegments)
				 for name in channelNames])
			for par in self.oscDevicePars:
				par.enable = True
			oscControlAddressScopes = []
			oscDeviceSize = 17 if 'oscIn9' in self.oscDeviceInfo['aPars'] else 9
			for i in range(1, oscDeviceSize):
				inOutIndex = []
				par = getattr(self.ownerComp.par, 'Macroosc' + str(i))
				par.enable = True
				aPars = [self.oscDeviceInfo['aPars']['oscIn' + str(i)],
						 self.oscDeviceInfo['aPars']['oscOut' + str(i)]]
				for aPar in aPars:
					lomExpression = sendDeviceExpr + '.' + \
									aPar['expression']
					valueAddress = returnAddressBase + '/' + aPar['name'] \
								   + '/value'
					listener = (lomExpression, 'value', valueAddress,
								ownerId)
					oscControlAddressScopes.append(valueAddress)
					self.addListener(listener, useBaseOSC=False)
					inOutIndex.append(aPar['index'])
				self.InOutIndexes.append(inOutIndex)
				# Have to delay to prevent feedback loop on startup
				run('op(' + str(self.ownerComp.id) + ').ext.'
					'TDAbletonCompBaseExt.sendMacroOSCInOut(' + str(i) +
					')', delayMilliSeconds=1000, delayRef=op.TDResources)
				# self.sendMacroOSCInOut(i)
				sending = self.MacroOSCInOut(i)[0]
				if sending:
					self.MacroOSCSendAddresses.append(
						self.deviceChannel + '/macro' + str(i))
			self.OSCControlsInDAT.par.addscope = \
				' '.join(oscControlAddressScopes)
			self.OSCControlsInDAT.par.active = \
				self.ownerComp.par.Connect.eval()

			# oscin ready to go
			self.checkDeviceEnable()
			self.onSendCountChanged()

	def onOutParChange(self, par):
		if par.name.startswith('Macro') and par.readOnly:
			return
		TDAbletonCompBaseExt.onOutParChange(self, par)

	def onDeviceInvalid(self):
		"""
		Call this when we don't have a valid device, to disable stuff
		:return:
		"""
		for info in self.devicePars:
			if info is not None:
				getattr(self.ownerComp.par, info[0]).enable = False
		self.ownerComp.par.Devicename = ''
		self.ownerComp.par.Devicename.enable = False
		self.OSCDeviceInCHOP.par.oscaddressscope = ''
		self.checkDeviceEnable()
		self.OSCControlsInDAT.par.active = False
		self.deviceOutAddress = ''

	def onAbletonNotify(self, info):
		TDAbletonCompBaseExt.onAbletonNotify(self, info)
		# Set device ports when connected
		if info['notificationType'] == 'connected':
			self.checkDeviceEnable()
			self.OSCDeviceInCHOP.par.port = self.TDAbletonComp.par.Inport.eval()
			self.OSCControlsInDAT.par.port = \
				self.TDAbletonComp.par.Inport.eval()
		elif info['notificationType'] == 'disconnected':
			self.checkDeviceEnable()
			self.onSendCountChanged()
		elif info['notificationType'] == 'lomNameChanged':
			deviceInfo = self.deviceInfo
			if deviceInfo is None:
				return
			changedObj = info
			devicePtr = deviceInfo['lomInfo']['ptr']
			if changedObj['ptr'] == devicePtr:
				self.ownerComp.par.Devicename = changedObj['name']
				validName = self.validChannelName(changedObj['name'])
				if info['name'] != validName:
					self.setObjectName(validName)
			else:
				# check for rack macro name changes
				try:
					changedObj['parentInfo']['ptr']
				except:
					return
				if changedObj['parentInfo']['ptr'] == devicePtr:
					self.setupListeners()

	def clearOSCIn(self):
		self.OSCDeviceInCHOP.par.resetpulse.pulse()
		TDAbletonCompBaseExt.clearOSCIn(self)

	def onParPulse(self, par):
		if par.name in [p.name for p in self.rackInfo.values()]:
			if not self.TDAbletonComp.Connected:
				return
			for name, p in self.rackInfo.items():
				if p.name == par.name:
					break
			TDAbletonCompBaseExt.addDevice(self, name + '.adg', name)
		elif par.name == 'Recallmacrovariation':
			self.RecallMacroVariation()
		else:
			TDAbletonCompBaseExt.onParPulse(self, par)

	def onParValueChange(self, par, val, prev):
		if par.name == 'Devicename':
			deviceInfo = self.deviceInfo
			if deviceInfo:
				if self.oscDeviceInfo:			
					# make sure device name is a valid channel name or there'll
					# be problems receiving data		
					val = self.validChannelName(val)
				if par.eval() != val or deviceInfo['lomInfo']['name'] != val:
					self.setObjectName(val)
		elif par.name == 'Output':
			self.updateLOMPars()
		elif par.name == 'Connect':
			self.checkDeviceEnable()
			TDAbletonCompBaseExt.onParValueChange(self, par, val, prev)
		elif par.name == 'Stripdeviceprefixsegments':
			self.OSCDeviceInCHOP.par.resetpulse.pulse()
			if self.ownerComp.par.Connect:
				self.setupListeners()
		elif par.name == 'Macrososconly':
			self.setupListeners()
		elif par.name.startswith('Macroosc'):
			self.sendMacroOSCInOut(int(par.name[8:]))
			run(self.setupListeners, delayMilliSeconds=500, 
	   			delayRef=op.TDResources)
		else:
			TDAbletonCompBaseExt.onParValueChange(self, par, val, prev)

	def checkDeviceEnable(self):
		self.OutCHOP.cook(force=True)
		self.OSCDeviceInCHOP.cook(force=True)

	def setObjectName(self, name, lomExpression=None):
		"""
		Change device's name
		:param name: new name
		:param lomExpression: expression to object or None to use FinalDevicePar
		:return:
		"""
		if not self.ownerComp.par.Connect:
			return
		if lomExpression is None:
			lomExpression = self.LOMParInfo(
				self.FinalDevicePar)['lomExpression']
		command = lomExpression + '.name = "' + name + '"'
		self.runRemoteCode(command)

	menuIndex2Tuple = {0: [1, 0], 1: [0, 1], 2: [1, 1], 3: [0, 0]}

	def MacroOSCInOut(self, macroNum):
		"""
		Get a list with [in, out] bools for in and out states of OSC device
		:param macroNum: 1-16
		:return: [in, out] bools
		"""
		par = getattr(self.ownerComp.par, 'Macroosc' + str(macroNum))
		return self.menuIndex2Tuple[par.menuIndex]

	def SetMacroOSCInOut(self, macroNum, inOut, value):
		"""
		Set the menu entry properly based on one of the elements
		:param macroNum: 1-16
		:param inOut: 0 for in, 1 for out
		:param value: boolean
		"""
		currentValue = self.MacroOSCInOut(macroNum)
		newValue = currentValue.copy()
		newValue[inOut] = value
		if newValue != currentValue:
			par = getattr(self.ownerComp.par, 'Macroosc' + str(macroNum))
			for index, pair in self.menuIndex2Tuple.items():
				if newValue == pair:
					par.menuIndex = index
					return

	def onSendCountChanged(self):
		if self.deviceChannel:
			offMacros = [str(x + 1) for x in range(16)] 
			if self.ownerComp.par.Connect and self.TDAbletonComp.Connected:
				for chan in self.OSCMacrosSendCHOP.chans():
					macroNum = chan.name.rsplit('/', 1)[-1][5:]
					macroAddress = self.deviceChannel + '/control' + macroNum
					self.TDAbletonComp.SendMaxOSC(macroAddress, [1])
					if macroNum in offMacros:
						offMacros.remove(macroNum)
					macroPar = getattr(self.ownerComp.par, 'Macro' + macroNum)
					macroPar.readOnly = True
			for macroNum in offMacros:
				macroAddress = self.deviceChannel + '/control' + macroNum
				self.TDAbletonComp.SendMaxOSC(macroAddress, [0])
				macroPar = getattr(self.ownerComp.par, 'Macro' + macroNum)
				macroPar.readOnly = False

	def sendMacroOSCInOut(self, macroNum):
		"""
		Send the values from Component Macro OSC parameter to Live
		:param macroNum: 1-16
		"""
		if not self.ownerComp.par.Connect or not self.oscDeviceInfo:
			return

		settings = self.MacroOSCInOut(macroNum)
		sendDeviceExpr, sendDevice = next(iter(self.SendDevices.items()))
		for inOut in range(2):
			command = sendDeviceExpr + '.parameters[' \
					  + str(self.InOutIndexes[macroNum - 1][inOut]) \
					  + '].value = ' + str(settings[inOut])
			self.runRemoteCode(command)

	def onControlsChange(self, address, args):
		control = address.rsplit('/', 2)[-2]
		inOut = int(control[3] == 'O')
		macroNum = int(control[5 + inOut:])
		self.SetMacroOSCInOut(macroNum, inOut, args[0])

	@property
	def deviceOutAddressStripped(self):
		strips = self.ownerComp.par.Stripdeviceprefixsegments.eval()
		address = self.deviceOutAddress[1:]
		for i in range(strips):
			slash = address.find('/')
			if slash == -1:
				address = ''
			else:
				address = address[slash + 1:]
		if address:
			return address + '/'
		else:
			return ''

	def updateMacroBinds(self, par, oldLabel):
		if oldLabel == par.label:
			return
		bindChain = TDF.bindChain(par, parsOnly=True)
		done = set()
		def updateBindReferences(targetPar):
			if targetPar in done:
				return
			done.add(targetPar)
			if targetPar.label == oldLabel:
				try:
					targetPar.label = par.label
				except:
					# builtin parameter or some other nonsense
					pass
			for bindRef in targetPar.bindReferences:
				if isinstance(bindRef, Par):
					updateBindReferences(bindRef)

		updateBindReferences(bindChain[-1])

	def onVariationCountChange(self, val):
		count = int(val)
		self.ownerComp.par.Macrovariation.menuNames = \
				[f'Variation {x+1}' for x in range(count)]		

	def RecallMacroVariation(self, index=None):
		"""
		Tell the rack device to recall the given macro variation

		Args:
			index (int or None): recall the given index. If None, use the index
			currently selected in the Macrovariation parameter.
		"""
		if not self.ownerComp.par.Connect:
			return
		if index is None:
			index = self.ownerComp.par.Macrovariation.menuIndex
		lomExpression = self.LOMParInfo(self.FinalDevicePar)['lomExpression']
		command = f'{lomExpression}.selected_variation_index = {index}\n'\
				f'{lomExpression}.recall_selected_variation()'
		self.runRemoteCode(command)
		