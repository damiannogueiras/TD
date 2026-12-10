#AbletonTrackExt

TDF = op.TDModules.mod.TDFunctions

TDAbletonCompBaseExt = \
					mod('abletonBase/TDAbletonCompBaseExt').TDAbletonCompBaseExt

CallbacksExt = mod('CallbacksExt').CallbacksExt

import bisect

class AbletonTrackExt(CallbacksExt, TDAbletonCompBaseExt):
	"""
	AbletonTrackExt sets up a 2 way connection with an Ableton track.
	"""
	def __init__(self, ownerComp):
		# The component to which this extension is attached
		CallbacksExt.__init__(self, ownerComp)
		TDAbletonCompBaseExt.__init__(self, ownerComp)
		self.mergeCHOP = self.ownerComp.op('merge_addDefaults')
		self.clipStatusDAT = self.ownerComp.op('merge_statusCol')

		TDF.createProperty(self, 'ReturnAddress', value='', readOnly=True,
						   									dependable=True)

		# clip stuff
		TDF.createProperty(self, 'ClipID', value='_', readOnly=True,
						   									dependable=True)
		self.ClipsTable = self.ownerComp.op('clipsTable')
		self.clipProps = ['playing_position', 'start_marker', 'end_marker',
					 		'loop_start', 'loop_end', 'looping']
		self.clipPars = [self.ownerComp.parGroup.Clipcolor, 
		   					self.ownerComp.par.Startmarker,
							self.ownerComp.par.Endmarker,
							self.ownerComp.par.Loopstart,
							self.ownerComp.par.Loopend,
							self.ownerComp.par.Looping] \
				if self.ownerComp.par['Clipcolorr'] is not None else []
		for p in self.clipPars:
			if p.readOnly:
				p.readOnly = False
				p.mode = ParMode.CONSTANT
				p.enableExpr = ''
			p.enable = False
		self.clipListeners = [] # clip listener keys
		TDF.createProperty(self, 'ClipExpression', value='',
						readOnly=True, dependable=True)
		TDF.createProperty(self, 'PlayingSlotIndex', value=-1,
						readOnly=True, dependable=True)
		TDF.createProperty(self, 'FiredSlotIndex', value=-1,
						readOnly=True, dependable=True)
		# clip slots
		TDF.createProperty(self, 'ClipSlots', value=[], readOnly=True,
						   									dependable=True)
		TDF.createProperty(self, 'WatchClips', value=False, readOnly=True,
						   									dependable=True)
		self._WatchClips.val = hasattr(self.ownerComp.par, 'Includeclipdata') \
							   and self.ownerComp.par.Includeclipdata.eval()

		# arrangement clip stuff
		self.AClipsCOMP = self.ownerComp.op('aClips')
		TDF.createProperty(self, 'WatchAClips', value=False, readOnly=True,
						   									dependable=True)
		TDF.createProperty(self, 'AClips', value=[], readOnly=True,
															dependable=True)
		self._AClipStartTimes = []
		self._AClipEndTimes = []
		self._WatchAClips.val = hasattr(self.ownerComp.par, 'Includeaclipdata')\
								and self.ownerComp.par.Includeaclipdata.eval()		
		if self.AClipsCOMP:
			self.AClipsDAT = self.ownerComp.op('outAClips')
			self.PlayingAClipDAT = self.ownerComp.op('playingAClip')
			self.AClipsCOMP.allowCooking = ownerComp.par.Includeaclipdata.eval()		
			self.aClipListeners = []
			TDF.createProperty(self, 'AClipExpression', value='',
							readOnly=True, dependable=True)
			TDF.createProperty(self, 'PlayingArrangementClipIndex', value=-1,
							readOnly=True, dependable=True)
			TDF.createProperty(self, 'PlayingArrangementClipColor', 
		      				value=[0,0,0], readOnly=True, dependable=True)

		# store these for when we need to do stuff with clips etc.
		self.lomExpression = ''
		# key for color listener (needed to set color)
		self.colorListener = None
		self.onClipColorChange()

	def setupListeners(self):
		# grab index before clear

		self.colorListener = None
		self.onColorChange()
		self.onClipColorChange()
		# make sure we have a valid track
		chainInfo = self.LOMParInfo(self.FinalChainPar)
		if not chainInfo:
			for parName in ['Mute', 'Solo', 'Crossfader', 'Cuevolume',
						'Panning', 'Trackactivator', 'Arm','Volume', 'Colorr',
						'Colorg', 'Colorb']:
				getattr(self.ownerComp.par, parName).enable = False
			self._ClipSlots.val = []
			self.disconnect()
			self._ReturnAddress.val = ''
			return

		oldReturnAddress = self.ReturnAddress

		# returnAddress: osc address that updates will be sent to from tda.
		# note that this must be a valid CHOP channel name
		self._ReturnAddress.val = returnAddress = chainInfo['returnAddress']

		if self.mergeCHOP:
			# do this before channels get wiped
			clipIndexChannel = self.mergeCHOP.chan('*playing_slot_index')
			if clipIndexChannel is not None and \
											oldReturnAddress == returnAddress:
				index = int(clipIndexChannel.eval())
			else:
				index = -1

		TDAbletonCompBaseExt.setupListeners(self)

		# use this to figure out what kind of chain we're dealing with
		chainExpression = chainInfo['lomInfo']['expression']

		# set up listener parameters
		# lomExpression: a Python expression to the live object in tda
		self.lomExpression = lomExpression = chainInfo['lomExpression']

		# id: unique id of the object requesting a listener
		ownerId = self.ownerComp.id
		# read only properties
		readOnlyProps = []

		# tracks
		if self.FinalChainPar == 'Track' \
					and self.ownerComp.par.Includeaudiodata.eval() \
					and not chainInfo['lomInfo']['hasMIDIOutput']:
			readOnlyProps = ['output_meter_left', 'output_meter_right',
							 'output_meter_level']
		# audio and midi tracks
		if chainExpression.startswith('track') and \
								hasattr(self.ownerComp.par, 'Includeclipdata'):
			readOnlyProps += ['playing_slot_index', 'fired_slot_index']
			self.clipListeners = [] # was already cleared in base setupListeners
			self._setClipSlots()
			self.setClipListeners(index)
			self._WatchClips.val = self.ownerComp.par.Includeclipdata.eval()
			self._WatchAClips.val = self.ownerComp.par.Includeaclipdata.eval()
		else:
			self._ClipSlots.val = []
			self._WatchClips.val = False
			self._WatchAClips.val = False
		# arrangement clips
		if chainExpression.startswith('track') and \
						getattr(self.ownerComp.par, 'Includeaclipdata', False):
			#readOnlyProps += ['playing_arrangement_clip_index']
			self.aClipListeners = [] # was already cleared in base
			self._setAClips() 
			# self.setAClipListeners(index)
			self._WatchAClips.val = self.ownerComp.par.Includeaclipdata.eval()
		else:
			self._AClips.val = []
			self._WatchAClips.val = False

		for prop in readOnlyProps:
			listener = (lomExpression, prop, returnAddress + '/' + prop,
						ownerId)
			self.addListener(listener, None)

		self.ownerComp.parGroup.Color.enable = True
		self.colorListener = (lomExpression, 'color', 
								returnAddress + '/chain_color', ownerId)
		self.addListener(self.colorListener, None)

		for property in  ['mute', 'solo', 'arm']:
			par = getattr(self.ownerComp.par, property.capitalize())
			if chainExpression.startswith('master_track'):
				par.enable = False
			elif property == 'arm' and not chainInfo['lomInfo']['canBeArmed']:
				par.enable = False
				par.val = 0
			else:
				listener = (lomExpression, property,
									returnAddress + '/' + property, ownerId)
				par.enable = True
				self.addListener(listener, par)

		# mixer stuff
		device = chainInfo['lomInfo']['devices']['# Mixer #']
		lomExpression += '.mixer_device.'
		for mixerProp in ['Crossfader', 'Cue Volume', 'Panning',
						  						'Track Activator', 'Volume']:
			parName = mixerProp.replace(' ', '').capitalize()
			returnAddressName = mixerProp.replace(' ', '_')
			par = getattr(self.ownerComp.par, parName)
			if mixerProp not in device['aPars']:
				par.enable = False
				par.val = 0
				continue
			par.enable = True
			propInfo = device['aPars'][mixerProp]
			mixerExpression = lomExpression + propInfo['expression']
			mixerAddress = returnAddress + '/__Mixer__/' + \
						   					returnAddressName + '/value'
			self.addListener((mixerExpression, 'value', mixerAddress, ownerId),
								par, propInfo['min'], propInfo['max'])

	def onParValueChange(self, par, val, prev):
		if par.name in ['Includeaudiodata', 'Includeclipdata', 
								'Includeaclipdata'] and self.Connected:
			self.setupListeners()
			self.clearOSCIn()
			if par.name == 'Includeaclipdata':
				if par.eval():
					self.AClipsCOMP.allowCooking = True
				else:
					run(f"args[0].AClipsCOMP.allowCooking = False",
						self, delayFrames=1, delayRef=op.TDResources)
		elif par.name.startswith('Color'):
			if self.Connected and par.enable and \
										self.colorListener in self.Listeners:
				i = self.ConvertRGBToInt(
						self.ownerComp.par.Colorr.eval(),
						self.ownerComp.par.Colorg.eval(),
						self.ownerComp.par.Colorb.eval()
				)
				self.setListener(self.colorListener, i, ignoreErrors=True)
				#self.onColorChange()
		elif par.name.startswith('Clipcolor'):
			if self.Connected and par.enable and self.ClipExpression:
				i = self.ConvertRGBToInt(
						self.ownerComp.par.Clipcolorr.eval(),
						self.ownerComp.par.Clipcolorg.eval(),
						self.ownerComp.par.Clipcolorb.eval()
				)
				self.runRemoteCode(self.ClipExpression + '.color = ' + str(i))
		else:
			TDAbletonCompBaseExt.onParValueChange(self, par, val, prev)

	def onParPulse(self, par):
		if par.name == 'Stopallclips':
			self.StopAllClips()
		else:
			TDAbletonCompBaseExt.onParPulse(self, par)

	def onOutputsChannelInit(self, channel, value):	
		if channel.endswith('chain_color'):
			self.onColorChange()
		elif channel.endswith('/color'):
			self.onClipColorChange()
		elif channel.endswith('/playing_position'):
			# hack. Dunno why we don't get /color for this
			self.onClipColorChange()
		else:
			TDAbletonCompBaseExt.onOutputsChannelInit(self, channel, value)	

	def onColorChange(self, chanName='*chain_color', parName='Color'):
		try:
			val = self.OutCHOP.chans(chanName)[0].eval()
			enable = True
		except:
			val = 0
			p = self.ownerComp.par[f'{parName}r']
			enable = False
			p.readOnly = False	
		else:
			if val == -1:
				val = 0
				p = self.ownerComp.par[f'{parName}r']
				enable = False
				p.readOnly = False			
		self.ownerComp.par[f'{parName}r'], self.ownerComp.par[f'{parName}g'], \
				self.ownerComp.par[f'{parName}b'] = \
												self.ConvertIntToRGB(int(val))
		self.ownerComp.parGroup[f'{parName}'].enable = enable

	def onClipColorChange(self):
		if self.ownerComp.par['Clipcolorr'] is None:
			return
		self.onColorChange('*/color', 'Clipcolor')

	def onAbletonNotify(self, info):
		TDAbletonCompBaseExt.onAbletonNotify(self, info)
		if info['notificationType'] in ['clipSlotChanged']:
			try:
				trackPtr = int(self.ownerComp.par.Track.eval())
			except:
				pass
			else:
				if info['parentInfo']['ptr'] == trackPtr:
					self._clipSlotChanged(info)
		elif info['notificationType'] == 'aClipChanged':
			try:
				trackPtr = int(self.ownerComp.par.Track.eval())
			except:
				pass
			else:
				if info['parentInfo']['ptr'] == trackPtr:
					self._aClipsChanged(info)
		elif info['notificationType'] == 'arrangementClipsChanged':
			try:
				trackPtr = int(self.ownerComp.par.Track.eval())
			except:
				pass
			else:
				if trackPtr == info['ptr']:
					self._aClipsChanged(info)
		elif info['notificationType'] == 'disconnected':
			self.setupListeners()

	def _clipSlotChanged(self, info):
		self._ClipSlots.modified()

	def _aClipsChanged(self, info):
		self._AClips.modified()	
		self._setAClips()

	def _setClipSlots(self):
		self._ClipSlots.val = self.LOMParInfo('Track')['lomInfo']['clipSlots']

	def _setAClips(self):
		self._AClips.val = self.LOMParInfo('Track')['lomInfo']['aClips']
		self._AClipStartTimes = []
		self._AClipEndTimes = []
		for clip in self._AClips.val:
			self._AClipStartTimes.append(clip['startTime'])
			self._AClipEndTimes.append(clip['endTime'])

	def GetAClipFromTime(self, time):
		"""
		Get the index (+1) of the arrangement clip that contains the given time.
		Returns -1 if no clip is found.
		"""
		start_times = self._AClipStartTimes
		if not start_times:
			return -1
		
		# Find the rightmost position where start_time <= time
		pos = bisect.bisect_right(start_times, time) - 1
		
		# Check if the found position contains the time
		if pos >= 0 and pos < len(start_times):
			end_times = self._AClipEndTimes
			start = start_times[pos]
			end = end_times[pos]
			if start <= time < end:
				return pos + 1
		return -1

	def onPlayingAClipChange(self):
		dat = self.PlayingAClipDAT
		if dat.numRows < 2:
			# no playing clip
			self._AClipExpression.val = ''
			self._PlayingArrangementClipColor.val = (0, 0, 0)
			# only do the following if we're displaying an aClip
			for p in self.clipPars:
				if p.readOnly:
					p.mode = ParMode.CONSTANT
					p.enable = False
					p.readOnly = False
					p.enableExpr = ''
		else:
			index = dat[1, 'index']
			self._AClipExpression.val = self.lomExpression \
					+ '.arrangement_clip[' + str(index) + ']'
			self._PlayingArrangementClipColor.val = \
					self.ConvertIntToRGB(dat[1, 'color'])
			for listener in self.clipListeners:
				if listener in self.Listeners:
					self.removeListener(listener)		
			if True or not self.clipPars[0].readOnly:	
				for p in self.clipPars:				
					p.enable = True
					p.readOnly = True
					p.enableExpr = "me.PlayingAClipDAT.numRows > 1"
				self.ownerComp.parGroup.Clipcolor.expr = \
										'me.PlayingArrangementClipColor[0]'
				self.ownerComp.par.Clipcolorg.expr = \
										'me.PlayingArrangementClipColor[1]'
				self.ownerComp.par.Clipcolorb.expr = \
										'me.PlayingArrangementClipColor[2]'
				self.ownerComp.par.Startmarker.expr = \
							"me.PlayingAClipDAT[1,'startMarker']"
				self.ownerComp.par.Endmarker.expr = \
							"me.PlayingAClipDAT[1,'endMarker']"
				self.ownerComp.par.Looping.expr = \
							"me.PlayingAClipDAT[1,'looping']"
				self.ownerComp.par.Loopstart.expr = \
							"me.PlayingAClipDAT[1,'loopStart']"
				self.ownerComp.par.Loopend.expr = \
							"me.PlayingAClipDAT[1,'loopEnd']"

	def setClipListeners(self, index=None, isAClip=False):
		if not self.Connected:
			self.onClipColorChange()
			return
		# remove old listeners
		for listener in self.clipListeners:
			if listener in self.Listeners:
				self.removeListener(listener)
		# get out of aClipMode
		if self.AClipsCOMP:
			if self.PlayingAClipDAT.numRows < 2:
				for p in self.clipPars:	
					if p.readOnly:			
						p.mode = ParMode.CONSTANT
						p.readOnly = False	
						p.enableExpr = ''		
		# figure out clip expression
		if index is None:
			index = self.PlayingSlotIndex
		if self.ClipID != str(index):
			for name in [c.name for c in self.OSCInCHOP.chans('*__clip__*')]:
				self.OSCInCHOP[name].destroy()	
			self._ClipID.val = str(index) if index >= 0 else '_'
		if index >= 0 and self.ClipSlots[index]['clip']:
			clipExpression = self.lomExpression + '.clip_slots[' + \
													str(index) + '].clip'
		else:
			clipExpression = ''
		self._ClipExpression.val = clipExpression
		if self.ClipExpression and index >= 0:
			self.ownerComp.parGroup.Clipcolor.enable = True	
			self.ownerComp.parGroup.Clipcolor.readOnly = False	
			if self.ownerComp.par.Includeclipdata.eval():
				self.clipListeners = []
				for prop in self.clipProps:
					par = getattr(self.ownerComp.par,
								prop.replace('_', '').capitalize(), None)
					listener = (self.ClipExpression, prop,
							self.ReturnAddress \
									+ f'/__clip__/{index}/' + prop,
							self.ownerComp.id)
					self.clipListeners.append(listener)
					if par is not None:
						self.addListener(listener, par)
						par.enable = True
						par.readOnly = False
					else:
						self.addListener(listener)
		else:
			try:
				self.OSCInCHOP.chans('*/color')[0].destroy()
			except:
				pass
			self.ownerComp.parGroup.Clipcolor.enable = False	
			self.ownerComp.parGroup.Clipcolor.readOnly = False
			for prop in self.clipProps:
				par = getattr(self.ownerComp.par,
							prop.replace('_', '').capitalize(), None)
				if par is not None:
					par.enable = False
					par.readOnly = False
			self.clipListeners = []
		self.onClipColorChange()

	def onClipStatusChange(self):
		#debug(int(self.mergeCHOP.chan('*playing_slot_index')))
		try:
			playingSlot = int(self.mergeCHOP.chan('*playing_slot_index'))

		except:
			playingSlot = -1
		try:
			firedSlot = int(self.mergeCHOP.chan('*fired_slot_index'))
		except:
			firedSlot = -1

		# callbacks
		if playingSlot != self.PlayingSlotIndex:
			doCallback = self.ownerComp.par.Enablecallbacks and \
						 not(playingSlot < 0 and self.PlayingSlotIndex < 0)
			self._PlayingSlotIndex.val = playingSlot
			self.setClipListeners()
			if doCallback:
				try:
					clipInfo = self.ClipSlots[playingSlot]['clip'] \
													if playingSlot >=0 else None
				except:
					clipInfo = None
				if clipInfo:
					infoDict = {'name': clipInfo['name'],
								'filePath': clipInfo['filePath'],
								'color': clipInfo['color'],
								'index': playingSlot}
				else:
					infoDict = {'name': None,
								'filePath': None,
								'color': None,
								'index': playingSlot}
				self.DoCallback('onPlayingClipChanged', infoDict)
		if firedSlot != self.FiredSlotIndex:
			doCallback = self.ownerComp.par.Enablecallbacks and \
						 not(firedSlot < 0 and self.FiredSlotIndex < 0)
			self._FiredSlotIndex.val = firedSlot
			if doCallback:
				try:
					clipInfo = self.ClipSlots[firedSlot]['clip'] \
													if firedSlot >=0 else None
				except:
					clipInfo = None
				if clipInfo:
					infoDict = {'name': clipInfo['name'],
								'filePath': clipInfo['filePath'],
								'color': clipInfo['color'],
								'index': firedSlot}
				else:
					infoDict = {'name': None,
								'filePath': None,
								'color': None,
								'index': firedSlot}
				self.DoCallback('onFiredClipChanged', infoDict)

	def RefreshArrangement(self):
		"""
		Update the arrangement clips for this track.
		"""
		lomExpression = self.LOMParInfo('Track')['lomExpression']
		if 'tracks' in lomExpression:
			self.runRemoteCode(f"TDA.updateAClips({lomExpression})", 
		      		overrideListenOnly=True)
	
	def SetClipInfo(self, clipSlot, start_marker=None, end_marker=None, 
					 looping=None, loop_start=None, loop_end=None):
		"""
		Set info for the clip slot at index clipSlot. Only provided arguments
		will be set.
		"""
		if clipSlot < len(self.ClipSlots) and self.lomExpression:
			if start_marker is not None:
				self.runRemoteCode(self.lomExpression +
							'.clip_slots[' + str(clipSlot) + 
								'].clip.start_marker = ' + str(start_marker))
			if end_marker is not None:
				self.runRemoteCode(self.lomExpression +
								'.clip_slots[' + str(clipSlot) + 
									'].clip.end_marker = ' + str(end_marker))
			if looping is not None:
				self.runRemoteCode(self.lomExpression +
								'.clip_slots[' + str(clipSlot) + 
									'].clip.looping = ' + str(looping))
			if loop_start is not None:
				self.runRemoteCode(self.lomExpression +
								'.clip_slots[' + str(clipSlot) + 
									'].clip.loop_start = ' + str(loop_start))
			if loop_end is not None:
				self.runRemoteCode(self.lomExpression +
								'.clip_slots[' + str(clipSlot) + 
									'].clip.loop_end = ' + str(loop_end))
		else:
			debug("FireClipSlot - Invalid clip slot:", clipSlot)
	
	def FireClipSlot(self, clipSlot):
		"""
		Fire (trigger) the clip slot at index clipSlot
		"""
		if clipSlot < len(self.ClipSlots) and self.lomExpression:
			self.runRemoteCode(self.lomExpression +
							   '.clip_slots[' + str(clipSlot) + '].fire()')
		else:
			debug("FireClipSlot - Invalid clip slot:", clipSlot)

	def StopClipSlot(self, clipSlot):
		"""
		Stop the clip slot at index clipSlot
		"""
		if clipSlot < len(self.ClipSlots) and self.lomExpression:
			self.runRemoteCode(self.lomExpression +
							   '.clip_slots[' + str(clipSlot) + '].stop()')
		else:
			debug("FireClipSlot - Invalid clip slot:", clipSlot)

	def StopAllClips(self):
		"""
		Stop all clips from playing
		"""
		if self.lomExpression:
			self.runRemoteCode(self.lomExpression + '.stop_all_clips()')

	@property
	def ClipPrefix(self):
		try:
			return self.ChanNameStripped(self.ReturnAddress + '/__clip__/') + \
					self.ClipID + '/'
		except:
			return ''

	@property
	def ClipColor(self):
		cell = self.ClipsTable[self.ClipID, 4]
		if cell is None or cell.val == '':
			return -1
		else:
			return cell.val