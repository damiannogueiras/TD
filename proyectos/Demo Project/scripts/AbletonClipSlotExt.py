#AbletonClipExt

from copy import deepcopy
TDF = op.TDModules.mod.TDFunctions

TDAbletonCompBaseExt = \
					mod('abletonBase/TDAbletonCompBaseExt').TDAbletonCompBaseExt
AbletonTrackExt = op('AbletonTrackExt').module.AbletonTrackExt

class AbletonClipSlotExt(AbletonTrackExt):
	"""
	AbletonClipExt sets up a 2 way connection with an Ableton clip.
	"""
	clipControlPars = ['Fireclip', 'Stopclip']
	midiPars = ['Midiclipoutput', 'Midicliptimerange1', 'Midiclipnoterange1']
	def __init__(self, ownerComp):
		AbletonTrackExt.__init__(self, ownerComp)
		TDF.createProperty(self, 'ClipInfo', dependable=True, readOnly=True)

		self.notesListener = None
		self.clipExpression = None
		self.updatingLOMPars = False
		self.OSCNotesInDAT = ownerComp.op('oscin_notes')
		self.OSCNotesTable = ownerComp.op('notes')
		self.py3 = True # for note clip commands
		self.onClipColorChange()

	def setupListeners(self):
		for p in self.clipPars:
			p.enable = False
		AbletonTrackExt.setupListeners(self)
		self.setClipListeners()

	def updateLOMPar(self, lomPar, lomInfo):
		"""
		Apply filters to base method.
		Track will be filtered for midi tracks.
		Device will be filtered for TDA_MIDI M4L devices only

		Base method:
		Updates a Live Object Model parameter (Track, Device, Parameter)
		lomPar is the parameter
		lomInfo is the associated dictionary from self.SongInfo

		 menuLabel is LO.name, menuName is LO pointer or
		 	'None' if None
		 	'Not_Found' if  not found
		 if lomInfo is None, set val to 'None' with no other menu options
		"""
		newLOMInfo = dict()
		# only include tracks with clip slots
		if lomPar.name == 'Track' and lomInfo:
			for chainInfo in lomInfo.values():
				if chainInfo['clipSlots']:
					newLOMInfo[chainInfo['name']] = chainInfo
		return TDAbletonCompBaseExt.updateLOMPar(self, lomPar, newLOMInfo)

	def updateLOMPars(self, level='Song', setupListeners=True):
		self.updatingLOMPars = True
		AbletonTrackExt.updateLOMPars(self, level, setupListeners)
		chainInfo = self.LOMParInfo(self.FinalChainPar)
		# midi view pars
		if chainInfo and chainInfo['lomInfo']['hasMIDIInput']:
			self.ownerComp.par.Midiclipoutput.enable = True
			self._setupMIDIPars()
		else:
			for p in self.midiPars:
				getattr(self.ownerComp.par, p).enable = False
		# Slot par
		slotPar = self.ownerComp.par.Slot
		menuLabels = ['None']
		menuNames = ['None']
		if chainInfo:
			for slot in chainInfo['lomInfo']['clipSlots']:
				menuInfo = self._clipMenuInfo(slot)
				menuLabels.append(menuInfo['label'])
				menuNames.append(menuInfo['name'])
				slotPar.menuLabels = menuLabels
				slotPar.menuNames = menuNames
			for p in self.clipControlPars:
				getattr(self.ownerComp.par, p).enable = True
			slotPar.enable = True
		else:
			for p in self.clipControlPars:
				getattr(self.ownerComp.par, p).enable = False
			slotPar.enable = False
		# setup slot
		if slotPar.eval() != 'None' \
						and slotPar.menuIndex >= len(menuNames) \
						and slotPar.mode == ParMode.CONSTANT:
			slotPar.val = 'None'
		self.updatingLOMPars = False
		self._setupSlotListener()

	@staticmethod
	def _clipMenuInfo(clipSlotInfo):
		label = str(clipSlotInfo['index'])
		if clipSlotInfo['clip']:
			label += ' (' + clipSlotInfo['clip']['name'] + ')'
		else:
			label += ' (Empty)'
		name = 'slot' + str(clipSlotInfo['index'])
		return {'name': name, 'label': label}

	def _setupMIDIPars(self):
		if self.ownerComp.par.Midiclipoutput.enable \
					and self.ownerComp.par.Midiclipoutput:
			for p in self.midiPars:
				if p != 'Midiclipoutput':
					getattr(self.ownerComp.par, p).enable = True
		else:
			for p in self.midiPars:
				if p != 'Midiclipoutput':
					getattr(self.ownerComp.par, p).enable = False

	def checkLOMParErrors(self, *args, **kwargs):
		TDAbletonCompBaseExt.checkLOMParErrors(self, *args, **kwargs)

	def onParValueChange(self, par, val, prev):
		if par.name == 'Slot':
			self.setClipListeners()
		elif par.name == 'Midiclipoutput':
			self._setupMIDIPars()
			self._setupSlotListener()
		elif par.name.startswith('Midiclip'):
			self._setupSlotListener()
		else:
			AbletonTrackExt.onParValueChange(self, par, val, prev)			

	def onParPulse(self, par):
		if par.name == 'Fireclip':
			if self.ownerComp.par.Slot.menuIndex:
				self.FireClipSlot(self.ownerComp.par.Slot.menuIndex - 1)
			# if self.ClipInfo:
			#	self.FireClipSlot(self.ClipInfo['index'])
			else:
				self.StopAllClips()
		elif par.name == 'Stopclip':
			self.StopClipSlot(self.ClipInfo['index'])
		else:
			AbletonTrackExt.onParPulse(self, par)

	def setClipListeners(self, index=None):
		if not self.updatingLOMPars:
			self._setupSlotListener()
		slot = self.ownerComp.par.Slot
		index = int(slot.eval()[4:]) if slot != 'None' else -1
		try:
			if index != -1 and not self.ClipSlots[index]['clip']:
				index = -1
		except:
			index = -1
		AbletonTrackExt.setClipListeners(self, index)

	def _setupSlotListener(self):
		par = self.ownerComp.par
		# remove notesListener
		if self.notesListener:
			self.removeListener(self.notesListener)
		self.OSCNotesInDAT.par.addscope = ''
		self.OSCNotesInDAT.par.clear.pulse()
		self.OSCNotesTable.clear()
		self.clipExpression = None
		# setup slot
		slot = par.Slot
		slotNum = int(slot.eval()[4:]) if slot != 'None' else -1
		chainInfo = self.LOMParInfo(self.FinalChainPar)
		if chainInfo:
			if slot == 'None' or not self.ClipSlots[slotNum]['clip']:
				par.Stopclip.enable = False
				self._ClipInfo.val = None
			else:
				par.Stopclip.enable = True
				self._ClipInfo.val = chainInfo['lomInfo']['clipSlots']\
														[int(slot.eval()[4:])]
				if par.Midiclipoutput.enable and par.Midiclipoutput:
					# add notesListener
					self.clipExpression = self.lomExpression + \
									'.clip_slots[' + str(slotNum) + '].clip'
					if self.py3:
						noteRange = [str(par.Midiclipnoterange1),
								str(par.Midiclipnoterange2),
								str(par.Midicliptimerange1),
								str(par.Midicliptimerange2)]
						func = 'get_notes_extended'
					else:
						noteRange = [str(par.Midicliptimerange1),
								str(par.Midiclipnoterange1),
								str(par.Midicliptimerange2),
								str(par.Midiclipnoterange2)]
						func = 'get_notes'
					specialProperty = f'{self.clipExpression}.{func}('\
										f'{", ".join(noteRange)})'
					self.notesListener = ('*MIDINotes', specialProperty,
											'/midiclip' + self.ReturnAddress +
										  		'/' + slot.eval() + '/notes/' +
										  		'/'.join(noteRange),
											self.ownerComp.id)
					self.OSCNotesInDAT.par.addscope = self.notesListener[2]
					self.addListener(self.notesListener, useBaseOSC=False)

	def _clipSlotChanged(self, info):
		AbletonTrackExt._clipSlotChanged(self, info)
		menuLabels = self.ownerComp.par.Slot.menuLabels
		menuLabels[info['index'] + 1] = self._clipMenuInfo(info)['label']
		self.ownerComp.par.Slot.menuLabels = menuLabels
		self.setClipListeners()
		# debug(info['index'], menuLabels[info['index'] + 1])

	def ClipCommand(self, command):
		"""
		Send this command to the selected clip.

		command: a string to be sent to the Live clip object.

		For a list of clip commands, search for "Clip.Clip" at:
		http://julienbayle.net/PythonLiveAPI_documentation/Live9.6.xml

		"""
		try:
			self.runRemoteCode(self.clipExpression + '.' + command)
		except:
			debug(self.ownerComp.path, ' - Invalid ClipCommand',
				  self.clipExpression, command)

	def SetNotes(self, notes):
		"""
		Send a set notes command to the chosen clip.

		notes: a tuple of tuples in the form
									(pitch, time, duration, velocity, mute)
			pitch: MIDI (0-127 int)
			time: Beat (0-4 float)
			duration: in beats
			velocity: MIDI (0-127 int)
			mute: 1 to mute, 0 to play
		"""
		if self.py3:
			self.ClipCommand(f'add_new_notes(['\
					f'Live.Clip.MidiNoteSpecification(*n) for n in {notes}])')
		else:
			self.ClipCommand(f'set_notes({notes})')

	def RemoveNotes(self, timeStart, pitchStart, timeEnd, pitchEnd):
		"""
		Remove all notes that start in the given time range.

		timeStart: Beat (0-4 float)
		pitchStart: MIDI (0-127 int)
		timeEnd: number of beats from timeStart to end of removal area
																	(0-4 float)
		pitchEnd: number of notes from pitchStart to bottom of removal area
																	(0-127 int)
		"""
		if self.py3:
			self.ClipCommand(f'remove_notes_extended({pitchStart}, {pitchEnd},'\
								f'{timeStart}, {timeEnd})')
		else:
			self.ClipCommand(f'remove_notes({timeStart},'
						 f'{pitchStart}, {timeEnd}, {pitchEnd})')
