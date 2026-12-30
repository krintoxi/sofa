# Sofa Box OS: what's new

Each version gets its own release on GitHub, "Sofa Box OS X.Y.Z", with its card to download:
<https://github.com/krintoxi/sofa/releases?q=box-os>. The newest card (testing) is always at
<https://github.com/krintoxi/sofa/releases/tag/sofa-box>, and the stable card (tried on a real box) at
<https://github.com/krintoxi/sofa/releases/tag/sofa-box-stable>.

A new version: change the number in `deploy/sofa-box/VERSION`, add a section here, and merge to `main`.
GitHub builds the card and makes the release by itself.

## 1.1.176

**Kharrow takes better care of your characters.** This one is about what's kept, not how it plays.

- **A damaged save can't break the game.** Every part of a save is checked as it's opened. What's whole is kept, and what makes no sense is
  left out.
- **Nothing is written over what can't be read.** Before, a save the game couldn't open was replaced the next time it saved. Now it's put by
  on the same device first, just as it was, and the title screen says so.
- **A save from a newer version is left alone.** If you go back to an older version, or a second box is behind, the title screen asks you to
  update. Nothing is saved until you do.

Your characters open as they are.

## 1.1.175

**Kharrow: somewhere to walk to.** Each region has a great landmark now, tall enough to see from far across the country, and the map fills
in as you go.

- **The landmarks:** Old Hollowback, the Drowned Bell, the Long Stair, the First Anvil and the Sky Loom. The first time you reach one it pays
  you some coin. A rest there heals you and lends you a boon for a minute, once every ten minutes.
- **Thirty small places**, six to a region: broken watchtowers, rings of stones, camps, arches, carts, and the bones of something big. Walk up
  to one to find it. Each pays a little, and the sixth in a region pays five times over.
- **The map** is bare paper until you've been near. It marks the small places it has uncovered, in gold once you've found them, and counts
  them for each region. A character from before this keeps the country round every gate and well they had woken, and the way to it.

In 2D, houses now show you their front. They had their backs turned.

The wells, the gates, the camps and the Thornhollow are where they were. Fights are as they were, and your saves open as they are.

## 1.1.174

**Kharrow: the country to the horizon.** On a strong computer the land no longer stops in grey air 60 to 90 metres off. It goes on, forest,
fen, crag and lava, to the peaks round its edge.

- **What you see** is what's there: the same trees in the same places, the houses, wells and gates of every camp, in the light and the weather
  of the hour.
- **How far you see**, in the graphics options, says **To the horizon** on a computer that draws it. **Near** and **Far** are as they were.
- **What it takes:** some 35 MB on the graphics chip, and about a tenth of a millisecond more a picture on the Mac mini it was measured on. If
  a computer can't keep up, the game leaves it out by itself, as it does with the rest of its fullest look.

A Raspberry Pi keeps its plain look and its pace. Fights are as they were, and your saves open as they are.

## 1.1.173

**Kharrow: a way home from the wild.** Far out in the open country, take hold of the thread and it draws you back to Brinkstead's square.

- **How.** Press **H**, or choose **Follow the thread home** in the pause menu or on the map. A small house beside the play says it's ready.
  It takes six seconds, standing still.
- **What stops it.** Moving, or being hit, breaks it off, and that costs nothing. It won't start with something after you, or close to
  Brinkstead. Under the ground there's **Back to Brinkstead**, as before.
- **The wait.** Once it has taken you home it needs twenty minutes, whether you play or not. The menu and the map say how long is left.

In 2D, a charge's red warning no longer breaks up when it runs into the rock past a room's wall.

Lairs and fights are as they were otherwise, and your saves open as they are.

## 1.1.172

**Kharrow: no blow without its warning.** On a box that draws Kharrow in 2D, the red on the ground could go missing, whole, when any corner
of it was behind the eye: most often a long charge. It's now cut off there, and the rest is drawn. Discs, rings and fans had the same fault.
Nothing about the fights has changed, and with a graphics chip nothing looks different.

## 1.1.171

**Ironmaw: smooth letters.** What's written over the picture (your health and armour, what a gun has left, messages, a level's name, a match's
board) is in the same lettering as the menus now, with clean edges, instead of blocks. It says the same, in the same places, and in capitals
as before. The small pictures beside the numbers keep their dots, as the world has. A Raspberry Pi keeps the plain letters, and so does a
machine with no graphics chip. Your saves open as they are.

## 1.1.170

**Kharrow: work that goes on.** Begin a rock, a tree or a herb, and your delver carries on from one to the next until you say otherwise.
Close the game, and they keep at it, slowly, until you're back. Lairs are as hard as they were: the same 112 fights played by both versions
come out the same to the last blow. Your saves open as they are.

- **On to the next.** When a rock or a tree is spent, the delver walks to the next of its kind and works that. With none up, they wait
  by the one that's soonest back. A step, a blow or a dodge ends it, and Options, Work can turn it off.
- **A full pack.** Near Brinkstead they carry it to your stash and come back to the work. Farther off they stop, bind the load up and send it home,
  which takes twelve seconds. What you carried for
  yourself stays with you while there's room. In a cave or down the Maw a full pack ends the work, as it did.
- **Something after them.** They put the tool down, fight it with plain blows, and take the work up again. Badly hurt, they drink a draught;
  hurt with nobody at the controls, they stop.
- **How it's going.** The skill's plate says how long to the next level at the pace you're keeping.
- **While you're away.** Close the game, and your delver works for up to eight hours at a twentieth of the pace they keep with you there. You
  come back to one screen that says what they made. It's skill and goods only: never coin, never gear, and never the last step to 75. They
  carry on with what they last gathered, or you choose: under Skills, mining, felling, picking herbs, smelting, tending a fire, weaving, or rest.
  Each of your delvers has their own work. A delver from before this version starts counting the first time you play them.
- **Walk there.** Choose a place on the map, and X (Walk there on a touch screen, OK again on a remote) takes you to it, on your mount if you
  have one. A step, a blow or a dodge stops it, and so does anything that comes after you.
- **All of it at once.** The furnace smelts every ore you can work at one press, and the Loom weaves every fibre.
- **Lesser finds.** Options can have common finds, or common and fine ones, salvaged as you pick them up. Never a set piece, and never one
  that's better than what you wear. It's off until you choose it.
- **Left alone.** At work with nobody at the controls, the game goes on for half an hour, then rests, and your delver works on at the slower pace.
  What you've done is kept as you close or leave the page, not only every forty-five seconds.
- **Open twice.** With the game open in two tabs or windows, the one left behind opens again on the newer save when you come back to it. It used
  to write its older one over it.

## 1.1.169

**Kharrow: fights and screens.** Blows you can hear and feel, warnings that show all of what's coming, pictures of the things
themselves, and one book for everything you look through. Lairs are as hard as they were: no number of theirs has changed, and the same
fights played by both versions, 112 of them, come out the same to the last blow. Your saves open as they are.

- **Blows.** Each weapon has a sound of its own, and so has what it lands on: shell cracks, bone rattles, iron rings. A foe leans from the
  blow, chips fly the way it went, and an axe is felt more than a blade. A crowd struck at once makes one sound, not twenty. Outside a lair
  you hear a foe draw back before it strikes, from the side it's on. A controller can shake with your blows, and Options can stop it.
- **Warnings.** Red on the ground is red on bright grass too, where it used to bleach to yellow, and it's as big as what strikes. A charge
  showed less than its width and went out as the run began; now it shows all of it until the run is over. The flat 2D picture, for a box
  with no 3D, shows the real shape of each warning, and other foes' warnings, which it never did.
  A Glowbat's swoop shows the way it will dart.
- **With your back to a wall.** The eye came in so close there that your delver dropped off the bottom of the picture. It now goes up over
  the wall and stays back, and shows both them and what they face.
- **Sounds a browser holds back.** A browser can keep a page silent until you've pressed something. Every sound asked for meanwhile was
  kept, for as long as that went on. Now they're let go.
- **Pictures.** The bag, the shops and your saved delvers show the thing itself: your own sword of its own metal, ore, bars, logs, cloth,
  gems, a draught, a creature to bind.
- **One book.** The bag, abilities, skills, map and your delver are pages with tabs. B opens it on a keyboard and M opens the map; from the
  pause menu, any page leads to the others: LB and RB, Page Up and Page Down, Rewind and Fast-forward on a remote, a click or a tap, or
  just the arrows, up from a page's top row.
- **A map.** The whole land, north up, with its regions and the level each is for, every well and gate, and how far each is. Choose a place
  and the small map points to it until you're there. Each floor below has its own.
- **Flowers.** They have petals and a heart now, and none is red: red on the ground means danger.

## 1.1.168

**Ironmaw: a softer light on the great ones.** When you hit the Furnace Warden or the Coldheart it lightens for a moment, every part in its own
colour, instead of its whole shape going white up to three times a second. The smaller creatures still go white, so that you see your
shots land.

## 1.1.167

**Kharrow: your delver.** On a computer with a graphics chip of its own, the character is made anew, and shows what you've done with
them. A Raspberry Pi and a phone keep the plain body and their frame rate; the screen for it is there for everyone.

- **A screen to see them.** "Your delver", in the pause menu: the camera comes round to them, and in to the face when that's what you're
  changing. Turn them with the right stick or a drag. Hair, cut, skin, build and cloth can be changed as often as you like, and a helm
  can be put by without losing what it does. Making a new delver works the same way.
- **Faces.** Five of them, with lids, lips and brows; four beards; four more cuts of hair, four more colours, two more skins.
- **Weapons.** Twenty-four, one for each metal of each kind, each its own shape and held in the hand as it should be: an axe rests on the
  shoulder, a staff stands on the ground, a blade is carried low at a run and snaps through in a blow.
- **What you've earned is on you.** Something from each lair hangs at the belt. A cord goes round the wrist for each craft at 20, and burns
  at 50. The buckle changes every ten levels. Gems set in a breastplate show, and each temper of a weapon, breastplate, gloves
  or boots is a small light on it. A delver from before has them already.
- **They stand as themselves.** A stance for each weapon, on guard when something is near, bowed when nearly done for. Left alone they look
  about, stretch, see to an edge, wipe the rain off, shiver, warm a hand at a fire, and sit down after a while. A step ends it at once.
- **Hands and a pack** of their own from the start, whole plate from cobalt up, and a cloak with ashsteel.
- Your saves open as they are, and nothing about fights or lairs has changed.

## 1.1.166

**Kharrow: easier to get on with.** Small things that were in the way, put right.

- **Nothing over your delver.** The plate that shows a skill growing is now by your life, on the left. It used to sit on top of the
  character. The camera's low setting frames them clear of the ability bar too.
- **Light a fire where you stand.** With a log in the pack, stand still a moment when you're hurt, or it's dark or raining, or
  you've never lit one, and the game offers it. A key, a button, a mouse press, a tap and a remote's OK all take it. It has left the
  pause menu, except for a TV's remote, which finds the fire, the mount and a draught there, and for a
  controller or a touch screen in a fight or a lair, whose two buttons are abilities then.
- **What's at hand.** A fire and your mount are at the right end of the ability bar, each with its key.
- **A mouse can press the bar:** abilities, the draught, the dodge, the fire and the mount.
- **New settings to start with:** attacking goes on once you attack, the view stays where you turn it, and the camera is low with the
  sky ahead. A Raspberry Pi 3 or 4 keeps the high camera, which is less work for it in the open country. What you had chosen yourself
  is kept, and a game played before asks you once whether to keep the new ones or put yours back.
- Arrow keys and a TV's remote go on walking. For whoever walks with W A S D or a mouse, they turn the view.
- Your saves open as they are.

## 1.1.165

**Kharrow: your abilities, your way.** Each of the sixteen abilities can now be taken two other ways, thirty-two in all.

- **A new screen, Abilities,** in the pause menu. Each ability comes as it always has, or one of two twists: Whirl can be three turns while
  you walk, or one that pulls everyone in. Fell the Sun can leave the ground burning, or roll away down the field. The Sea Remembers can
  fall twice, or set off as one great wave. Choosing is free, and you can change your mind whenever nothing is after you.
- **They open as you grow:** the first ability's at level 5, then 10, 14 and 18, for all four weapons. The pause menu says when there's
  something new.
- **Press it again.** Out and Back darts you home through whoever followed; Blink Twice steps once more. It's the same button, lit with a
  white rim while it can be used, so a remote or a thumb can do it.
- **New sights to go with them,** drawn by our own engine: shears swung all the way round, strings that snap and lash out, a flame
  left standing where you were. On a computer with a strong graphics card, whoever is held has a pale ring at their feet that closes
  as it runs out.
- **The lairs are as hard as they were.** A script fought two of the powers four hundred times with each twist, and the ones that made
  them easier were made gentler. A few reach or strike less while a power is awake, and their cards say so. A delver with no twist
  fights just as before.
- On a TV's remote, the very first press of an arrow moves you too; it used to be lost while the sound started.
- Your saves open as they are.

## 1.1.164

**Ironmaw, drawn anew.** The same nine levels, six arenas, weapons and enemies, the same rules and your own saves; the whole world you
see is new.

- **A foundry and a frozen lab you can believe in.** Riveted plate that weeps rust, fire brick with the heat behind it, lava under a dark
  crust; white lab panels, blue ice, snow under an aurora, a reactor with light in its floor. Lamps light the floor under them, walls
  stand in their own shade, and but for what flows, hardly two cells side by side are the same.
- **Enemies with a shape.** Those that walk have knees and a stride; each has a breath, and a way of standing that says what it's about to
  do: the gunner levels its rifle, the sapper's bomb glows as it goes up, the Bulwark's hammer rises over its plate. The Coldheart's chest
  swings open on a blazing core, and it's open for just as long as it can be hurt.
- **Seven weapons in gloved hands,** each with a kick or a swing of its own, and things to pick up that you can tell apart. A key card
  carries the sign of the door it opens.
- **Blasts of ragged fire and smoke,** chains, cables, icicles and drifts of snow about the place, and a title with company in it.
- **The great ones' own halls are drawn taller than they are,** so that you can see their heads. They fight as they did.
- **Painted beside the game.** Most of the pictures are made on another of the processor's cores, from the title on and while you play;
  until one is ready, the nearest there is stands in for it. (Options → Picture and speed → Drawing: on one core is about the picture
  on the screen; this goes on beside it.)
- **A Sofa Box on a Raspberry Pi** gets the new drawings, a little coarser.
- **Mended on the way:** seen from the side, an enemy faced the wrong way, so the Bulwark's plate showed at its back; the exit's switch
  never lit where the picture is drawn on several cores.

## 1.1.163

**Void Drifter, drawn anew.** The same four zones, ships, weapons and bosses, the same rules and your own saves; everything you see is new.

- **Ships and foes with a shape.** Each is a solid thing lit from one side, painted at every angle it can turn to, so its flanks catch the
  light as it comes about. The four ships are told apart by their outline, and the second player's by its colours too.
- **Four zones that look like four places:** a ringed giant behind the outer belt, an amber hive, a violet reef of crystal, and a black hole
  with its burning disc.
- **Bosses to look at.** The Maw opens, the Hive's bays light up before they launch, the Prism splits the light, and the Dreadnought's
  plates tear and burn as it's beaten. What's about to fire shows it first.
- **Blasts, trails and shots of their own** for each weapon, a bomb worth saving, rocks that break into pieces of their own stone, and a
  shield that flares on the side that's struck.
- **Screens in pictures:** a title with its own lettering, a hangar with the ships on their pads, a star map, a picture for each event and
  a station to shop at.
- **Painted while you choose.** The pictures are made a little at a time while you're on the title, in the hangar and at the map. Go
  straight in on a slow box and the first sector may take a few seconds: the map stays up with the jump drive charging, and the
  sector starts by itself. The sectors after it come almost at once.
- **A Sofa Box on a Raspberry Pi** gets the new drawings and keeps its plain light and its pace.

**Gloamwell.** On a slow box the title is there sooner, and the village is painted while you're on it: after a few seconds there, it opens
about four times as fast. A guardian that's hit lightens instead of flashing white, and the warning before its blow holds steady.

## 1.1.162

**Kharrow: creatures and movement.** On a computer with a strong graphics card, bodies move as if they weigh something.

- **A real run.** The delver's steps are worked out from the ground they cover: a foot that's down stays where it is, a walk grows into a
  run with a moment off the ground in it, and going back or sideways looks like that. They lean into a start, sit back as they stop and
  bank into a turn, and their feet find the ground on a slope.
- **Everyone has a walk of their own.** A Drowned One drags a leg, a golem rocks from foot to foot, an imp scampers bent low, a wraith
  drifts with no steps at all. Creatures on many legs step by the ground they cover, quicker as they go faster and backwards as they back away.
- **A mantle that streams.** With a mastery mantle or weapon on, the delver moves as smoothly as without: the mantle lifts out behind at a
  run and settles when you stop. A bow is held ready and a staff is carried upright.
- **Shade falls on bodies too.** Under a tree or beside a house, whoever's there is as dim as the ground; a foe about to strike stays easy to see.
- How fast anyone goes, how hard they hit and how the lairs play are just as they were. A Raspberry Pi, a phone and a plainer computer draw
  what they drew.

## 1.1.161

**Gloamwell, made over.** The same well, the same twenty-four floors and your own saves; how it answers, how it hits and how it looks
are new.

- **It answers at once.** A press made during a roll, a blow or the moment a hit lands is kept for a fifth of a second and done as soon as
  it can be. A roll cuts a blow short.
- **Blows with weight.** Three make a round, by holding the button as before or pressing it: two quick ones, each the other way, and a wide
  heavy third that stops a light creature in the middle of what it was about to do. You step into a blow, and what's hit flinches and is
  pushed back. A round does as much harm as three blows did before.
- **Everyone is drawn anew,** in twelve poses: the three Wickbearers in the armour and with the weapon they wear, every creature, the six
  guardians with a second look for their last stand, the villagers, the familiars and the eight mounts. You can see a blow coming in how
  its owner stands.
- **Six floors that look like six places,** Wickhollow with houses, a stall and a forge, and a title screen with the well cut open to its heart.
- **A screen in pictures.** Your life is a glass heart, your wick a candle, your skills gems and your depth a mark in the well. Numbers show for
  a moment when they change; far fewer words.
- **On a computer, a phone or a tablet that can take it:** letters that are smooth at any size, light in the torches' own colours that
  stops at walls and pillars, shadows that fall away from your lamp and the nearest torch, mist, and a blade that leaves its light behind.
- **A Sofa Box on a Raspberry Pi** gets the drawings and the controls, and keeps its plain light and letters.
- **Mended on the way:** when a second controller asked to join and then went back, the first player could no longer move; and walking away from a
  tree or a vein now stops the work.

## 1.1.160

**Kharrow has a sky that lives.** On a computer with a graphics chip of its own, at 720 lines and up. A Sofa Box on a Raspberry Pi, a phone
and a tablet keep the picture and the speed they had.

- **The hours go by.** Peach mornings, full noon, a low red sun, and a blue night with stars, lit windows, fireflies over the grass and a
  lantern of your own. A day takes about 25 minutes of play, and stops when you do.
- **Weather.** Clouds whose shadows cross the hills, grey spells, mist in the hollows at daybreak, and rain that leaves puddles and a shine
  on the ground. Each region has its own way with it: Fenmoor is seldom without mist, and in the Cinderreach it's ash that falls.
- **Only a look.** Foes, luck and what you find are the same at midnight in the rain as at noon. Rain and mist thin out when a blow is
  coming, and it's never too dark to see a warning.
- Options, Graphics, "Hours and weather" holds it at noon, as it was.

## 1.1.159

**Kharrow: caves worth going down into, and abilities worth throwing.** On a computer with a graphics chip of its own, at 720 lines and
up. A Sofa Box on a Raspberry Pi, a phone and a tablet keep the picture and the speed they had.

- **Every cave has a floor of its own.** Moss, roots and toadstools in the Verdant Reach; still pools that drip, shells and weed in the
  Drowned Deep; bones and candles in the Bone Halls; threads of light among the caps of the Fungal Dark; cogs, plates and molten cracks in
  the Rustfall Forge; ash, black glass and embers before the Ashen Throne; petals and thorn roots in the Thornhollow.
- **Dark with light in it.** Shafts of light with dust turning in them, mist along the ground, candles, glowing cracks, and rocks with
  moss or ash on their backs. Each depth has its own light and its own colours.
- **The first eight abilities are drawn in full:** Whirl, Lunge, Cleave, Warcry, Volley, Snare, Frost Ring and Blink. What they do hasn't
  changed. Arrows and bolts leave a soft tail.
- **Flames lick and smoke drifts,** in the caves, at your own fires and over Brinkstead's chimneys.
- It's the same cave either way: every rock, foe, chest and seam of ore is where it was. In a lair nothing on the floor stands up, so
  the red that warns you is always plain to see. Options, Graphics, "Stone, lamps and shine" turns it off.

**On every box, the words fit.** On a Raspberry Pi and without a graphics chip, a long notice ran off the screen, the keys under the bar were
bigger than their plates, and the demo's title ran into the purse and the place's name. They no longer do.

**On every box, a great ability no longer hangs in the air** when a lunge lands just as it ends.

## 1.1.158

**Creatures in finer coats.** Our 3D engine can now draw a moving creature in the colours of a picture, with grain, rust and
writing too small to be built, and it moves as lightly as before. No game uses it yet, and the games there are look and run the same.

## 1.1.157

**Words that fit, and buttons that keep theirs.** Two small mends in the games' engines. In the plain 2D way of our 3D games, a word asked
for at a size between two was measured smaller than it was drawn, so it could run over the edge of its plate. And on a touch screen,
the words a game puts on its own buttons no longer flash back to the plain letters now and then.

## 1.1.155

**Kharrow: a country worth stopping in.** On a computer with a graphics chip of its own, at 720 lines and up, the open country is drawn
anew. A Sofa Box on a Raspberry Pi, a phone and a tablet keep the picture and the speed they had.

- **Grass grows round you,** thick in the meadows and thin on the heath, short beside a path, with flowers in drifts. It bends in the
  wind and lies darker under a tree. Fell the tree and the grass is in the sun again.
- **The ground is four times as fine.** Paths are worn to earth with ruts in them, earth shows at the foot of trees and walls, and one
  region runs into the next.
- **Shade is soft and the colour of the sky.**
- **Spells light what they strike:** sparks with a glow round them, a tail behind what flies, dust where a blow lands. Fell the Sun no
  longer burns the picture white. In the caves it's all as it was.
- **No waiting for the land.** It's made a little in each picture as you walk.
- Options, Graphics, "Stone, lamps and shine" turns it off, and "Grass" sets how much grows. It's the same world either way: every tree
  and every wall is where it was, and your delvers are as you left them.

This version also brings 1.1.154, below: a pit in Ironmaw you can climb out of, and a demo that finds its way.

## 1.1.154

**Ironmaw's demo finds its way.** Left to play itself, it could stand in one place for a minute: it went for the nearest enemy even when
that one was behind a locked door. It goes for one it can reach now, else for a key, else for the switch at the end of the level. It
steps down where there's a drop, rides lifts both ways, goes round barrels and hot floors, and walks on when its shots don't get
through.

**No way to get stuck in the Intake Shaft.** The pit in the first hall, the one with the shells in it, was too deep to climb out of:
once down there you could only start the level again. It's half as deep now. And when a great one falls just as you leave for another
level, the new level no longer ends by itself.

## 1.1.153

**Void Drifter: an event no longer ends a run.** Between fights the map can send you to a freighter in distress, a derelict or a
trader. When it came to nothing you had to fly, the game was left in an empty sky with no way on, and the run was lost. You're back on
the map now. An event you meet a second time asks you again; before, it gave its last answer without asking.

This version also brings 1.1.152, below: quicker lettering for the 3D games in a browser with no graphics chip to use.

## 1.1.152

**Quicker lettering where there's no graphics chip to use.** Our 3D games keep a copy of their lettering in each colour. With more
colours on the screen than they kept, every copy was made again for every picture, which cost time in a browser that draws them
without the graphics chip. They now keep the colours in use and let go of the ones that aren't. Nothing looks different.

## 1.1.151

**Creatures that move without work.** The engine our 3D games share can now keep a creature's shapes on the graphics chip and move it
there, with nothing worked out or sent again for each picture. It is for bigger, finer creatures in the games to come. The games you have
look and play as they did.

## 1.1.150

**Kharrow: menus made of the world they're in.** Old bronze and dark stone, letters cut for it, and a violet thread let down to what
you've chosen.

- **The thread shows where you are.** It hangs from the beam at the top, winds round the row, the skill or the piece you're on, and
  moves with you. In the title it comes down from the stone in the O.
- **The bag** lays what you wear on a body, and each line of a piece says how much better or worse it is than yours. It counts the gems
  and the lining too, and names what you'd lose.
- **The shops and the Loom** have a card beside the list: the thing itself, what it takes and what you have of it. What you're short of is
  marked in the list as well.
- **Skills** hang on one beam, each in a ring that fills towards its next level. **Your delvers** are cards with their weapon on them.
- **While you play,** your life and focus, the map, the purse, a power's life and the bag at the side are the same metal as the skill bar.
  A power's life no longer lies near yours on a phone or a tablet, and nothing covers the marks on the map's edge.
- **On a phone,** upright too, everything keeps to its place and is big enough for a finger.
- All its pictures together are 185 KB, inside the game's own page. Your delvers are as you left them.

## 1.1.149

**Games too big for one page.** The third piece of work on the engine our 3D games share. The games you have look and play as they did.

- **A game can keep its data in files of its own** and fetch them while it plays: the creatures of one region, say. It shows how far it
  is, keeps the last few and lets go of the rest, so a long game doesn't fill a small box's memory.
- **Only its own files.** The engine asks for them from the game's own folder, on the address the page came from, and from nowhere else.
  The games still need nothing from the internet.

This version comes together with 1.1.146, 1.1.147 and 1.1.148, below: Kharrow's third and great abilities for the blade, the bow and
the staff, accents and a text box for the games' lettering, and coloured pictures in it.

## 1.1.148

**Pictures in a game's own writing.** The second piece of work on the engine our 3D games share. The games you have look and play as
they did.

- **Icons, portraits and cards in full colour** beside the letters, over the game's picture, drawn together with them in one go: it
  costs a small box next to nothing.

## 1.1.147

**The games' own lettering can write Spanish.** Work on the engine our 3D games share, for the games to come. The games you have look
and play as they did.

- **Accents**, in the pixel letters and the smooth ones: á é í ó ú ü ñ ¿ ¡, ç à â ê, and the other letters of western Europe.
- **A text box** for what somebody says: a few lines at a time, letter by letter, with a wait at a full stop. A press shows the rest, the
  next goes on.

## 1.1.146

**Kharrow: every weapon has its great blows.** The blade, the bow and the staff get their third ability, from level 3, and their great
one, from level 8, beside the axe's.

- **The blade.** Nine Strings: a harp of light stands up before you and you draw the blade across it; all it reaches are cut, and held a
  moment. The Last Shear: a pair of shears as long as a street opens over the field, and closes. Worst for those down its middle.
- **The bow.** Thistledown: leap back, and a thistle clock bursts where you stood and slows whatever chased you. Loomfall: threads hang
  down out of nowhere over the thick of them, all go tight, and you pull.
- **The staff.** Kindling Moths: five burning moths circle you and fly, one after another, at what comes near. The Sea Remembers: a ring
  of standing water rises round you with dark shapes swimming in it, and falls in, taking everyone with it.
- A dodge gets you out of the great ones, the harp and the moths before they land. Thistledown is off at once.
- A dodge at the last moment always counts now. Hop straight back from a foe and you could be out of reach before its blow came down,
  and got no slow breath and no sure blow for it.
- On a phone, the buttons' letters no longer flash back over their pictures.
- **The lairs are as hard as they were.** A power isn't held, slowed, stunned or moved by any of these, and in its lair the moths go only
  for the one you struck last yourself.

## 1.1.145

**Kharrow: a skill bar, and the axe's first two great blows.** The first piece of a bigger round on how the game fights.

- **A bar of abilities**, bottom centre, in old bronze: up to four to a weapon, 1 to 4 on a keyboard. What's ready, what's cooling (and for
  how many seconds) and what you've too little focus for can be told apart from the sofa. The third opens at level 3 and the great one at
  level 8, so a delver you already have may find new ones waiting.
- **The axe has all four.** Barrow Teeth: a row of old stones bursts up through everyone in line. Fell the Sun: the world dims, a low sun
  climbs behind you, and you haul it down on them. A dodge gets you out of either before it lands. The other weapons' come next.
- **Attacking that goes on by itself**, if you want it (Options, Attacking): each press, as before; going on once you attack; or by itself,
  at whatever comes after you. Your own hand always wins. A power in its lair is still fought by hand: nothing begins there by itself,
  goes on after a dodge or a hurt, or gives the finishing blow.
- **On a controller**, LB and LT are the third and the great one in a fight, and light a fire and call your mount the rest of the time.
- **On a phone**, each button shows the ability it is, how long till it's ready, and how many draughts are left.
- **With a TV's own remote** you can walk, dodge and fight: tap an arrow to walk, Play for the abilities (each at an arrow, a dodge on OK),
  Rewind for a draught, Fast forward to dodge.

## 1.1.144

**Cosmic Cascade, made over.** The eleventh game of the round: the same rules, puzzles, scores and speeds, under six skies. Solved
puzzles, bests, wins and today's score are kept.

- **Six skies**: first light over a world with its cities still lit, twin suns over the dunes, a ring of old stones round something
  green, a galaxy, a dying star, and the edge of a black hole. In Endless the sky changes every second level, while you play; each ten
  puzzles have one of their own.
- **Gems cut and lit**, each colour a shape of its own; a wild that turns, stones with fire in their cracks, and the gems a puzzle
  wants cleared set in gold with a star.
- **It answers at once.** While a board clears, the next gem already hangs over it: move it, slam it, swap it or fire the beam, and
  it's done the moment it's let go. Before, those presses were lost. A mouse works too.
- **Weight.** A slam leaves a streak and shakes the pile under it. A line lights up, breaks into shards, and what stood on it falls.
  Stones come down burning, what you send flies across to the other board, and a full tube of starlight burns a column from the top.
- **Pictures for words.** The next gems, the one held, the starlight and the level (a planet, with a light for each gem on the way to
  the next) stand beside the board. The puzzles are a map of sixty stars, joined up as you solve them. Results, the choice of who
  to play and what's new to you are pictures too. Records is gone from the menu: your best is beside the board as you play, your
  highest level and longest chain are with the results, the puzzles solved are on the map, wins are under each face. The number of two-player matches is kept but no longer shown.
- **Three pilots** to play against: a snail, a robot and something with too many eyes. They watch their gems, and mind losing.
- **On a phone** the pause button no longer covers where the gems come in, and against someone the buttons stand beside the boards
  and not over them. One player by touch and one on a controller works: before, each press on the controller cancelled the finger.
- **With a TV remote** a hint is in the pause menu. Two Players says when it needs a controller; before, one board stood there with nobody
  to play it.
- **Fixed:** in the last ten puzzles the hint left out the fifth gem, and could say there was no way when there was one. On a keyboard,
  R starts a puzzle again (the screen said ESC, which pauses). Screen shake is seen: the setting did nothing here.

For whoever makes games: `Low2D.Paint` holds what these skies and gems are made with, and a touch layout can stack its buttons
(`column`), place its pause button (`pauseAt`) and stay up beside a second player's controller (`SofaPad.touch.stay`).

## 1.1.143

**Pair Up, made over.** The tenth game of the round: the same twelve boards, stars and rules, on a real table. Boards cleared, best turns
and the board of the day are kept.

- **A picture under the cards.** Each pair you find leaves the table and uncovers its part of one: two koi, two swans, a whale and her
  calf, two owls on a snowy branch, the sun and the moon. Twelve boards, twelve pictures, and the Boards screen is now those twelve as
  cards: face down until they're open, blank until they're won.
- **Four tables**: a garden's by lantern light, a ship's with its chart and rope, a cabin's by the fire, an observatory's among the stars.
- **The cards are enamel on paper**, lit from one side. Each colour has a cut of its own, so twins can be told apart without telling
  the colours apart.
- **It answers at once.** A card asked for while two are showing is kept, and turns as soon as you've seen them; before, the press was
  lost. The cursor goes only to cards still in play. Point with a mouse, too.
- **Weight.** A card lifts, turns in perspective and is put down; a pair fly to each other and clap, and what they showed flies to
  your side of the table; two cards that swap cross over the others where you can follow them.
- **A pup, a cat or a fox** to play against, easy to hard: a face that watches the cards, and a paw that reaches over the table to
  turn one.
- **Pictures for words.** A candle burns down a turn at a time past its three stars. What's been found lies beside the board. A
  board's end, the choice of who to play and how many cards are pictures; twins and swaps are shown once, the first time you
  meet them. How to play and Records are gone from the menu: the best of each board is on the Boards screen, wins are under
  each face, and the day's best is on its line. The number of games played is kept but no longer shown.

## 1.1.141

**WYRD is now Kharrow.** The game and the world it's in have a new name: the lands of Kharrow. The town
in the middle of it, which was Hearthrim, is Brinkstead.

- Your delvers, their gear, your options and your links are as they were: the game keeps them where it always did.
- Its address is the same, so a phone that had WYRD on its home screen still opens it. The name under the icon may stay WYRD until the
  game is added again.

## 1.1.140

**Cinder Knight, made over.** The ninth game of the round: the same sixteen stages, four bosses and moves, in a land you can see
at last. A journey you've begun goes on where it was.

- **The land behind the dark.** A fault in how the dark was laid hid everything behind the stages: the hills, the furnaces, the
  crystal caves and the spire were there and never seen. Now they are, and all of it is drawn again: burnt woods under a low sun,
  brick kilns with fires behind bars, blue caves over still water, a frozen spire under the moon, with what belongs there standing
  and hanging about each stage. Your ember, the torches and the lanterns light the ground round them.
- **A new knight**, with a burning plume and a cloak that follows, sixteen poses, and every foe and boss redrawn, much larger for the
  bosses. A blow can reach all of a boss you can see.
- **Presses are kept.** A jump, a strike, a dash or a draught pressed a moment too early happens as soon as it can. A dash gets you out
  of a draught or the end of a blow, and a jump out of a dash.
- **Weight.** The third blow in a row goes further and hits harder; foes slide back, break off what they were doing and fly when
  they're beaten, and can be knocked into thorns and pools. A boss shakes apart.
- **You see it coming.** A sign over a foe's head says what it's about to do: gold costs a heart, red two.
- **Fairer.** One mistake costs one heart (a blow that threw you into thorns cost two). Raise the shield just as a blow lands and it
  costs no glow and throws the foe back. Frost veils, which stood in the way unseen, can be seen. The boss's room can't be left by
  jumping over its gate, and stays still while you jump.
- **In pictures.** Hearts, shards, embers, the boss's head by its strength, the road as one painted country, the forge and a stage's
  end: signs and numbers, few words. A new move is shown by the knight doing it, with its button. What each button does is shown
  once, when you first need it, and again when you pause.
- A phone shows DASH and SHIELD only once you've learned them, and the road, the forge and a stage's end can be tapped.
- **Mended:** a pause just as you reached the way out left you stuck there; CARRY ON could begin a new journey when the last one had been
  erased; the shrine taught its move again on each visit; the button that closed a new move's picture also jumped or struck.

## 1.1.139

**Rune Tactics, made over.** The eighth game of the round: the same fifteen battles, five heroes and rules, on a new field, with
half the presses. A campaign you've begun goes on where it was.

- **Point and strike.** A hero who's ready is always in your hand. Point at a foe and you see what the blow will do before you
  give it: the number, whether they'd fall, where a shove would send them, and what could strike back at you there. OK (A on a
  controller) walks over and strikes. OK on the hero opens their spells, as a row of pictures.
- **Nothing to wait for.** You can move the next hero while the last one is still walking. Hold OK and the foes' turn goes three
  times as fast.
- **Back takes a walk back**, one after another, until somebody strikes a blow.
- **The TV's remote plays it**: the arrows, OK and Back do everything. On a phone, tap a foe twice, or slide onto them and lift.
- **Weight.** Blows wind up, land and hold for a blink; whoever's hit slides, and the beaten topple, break up,
  melt, burst or fade, by what they are.
- **A new picture.** The field fills the screen: six lands in the light of their hour, trees and grass that move in the wind,
  fire that lights the ground round it, and every hero and foe drawn again, with twelve poses each.
- **In pictures.** Whose turn, the round, the foes left and each figure's life are signs, not lines of writing. The campaign's
  map is a painted country, and a won battle shows your heroes and what they've learnt.
- **No more stand-offs.** About one made-up field in fifty was cut in two by water and cliffs, so a skirmish on it couldn't be
  finished. Now everyone can get to everyone.

**Sofa's page no longer sticks on its opening screen.** The box sent a few bytes too many after some of Sofa's
answers, and the browser could lose the next one. Then a page opened from the box stayed on its opening screen until
it was opened again.

## 1.1.138

**Neon Dodge, made again.** The seventh game of the round: still three lanes, the pink jet and the yellow blocks, on a road
that now runs away to the horizon, in time with the music. Best scores are kept, and count the same.

- **On the beat.** Blocks come on the beats and half beats of a tune that follows the road, so what goes by, or bursts, does
  it on the drum. A press moves you in the same frame. At the last instant the world holds for a blink, and a press made in it
  still gets you out.
- **Cut it fine.** Leave a block's lane late and the road's rails light up, a little more each time. When they're full, OK (A on
  a controller) smashes everything in your way for eight beats. Or keep them full, and they save you once.
- **Always a way through.** Whichever free lane you're in as a row goes by, you can get on from it. There are trains now, too.
- **Five worlds**, each faster than the last, each reached through a door that shows it: the Grid under its sliced sun, Downtown in
  the rain, the Tunnel, the Coast at sundown, the Core.
- **In pictures.** Your best is a gold line across the road. A red arrow on the road warns you of the next block in your lane.
- It has a menu, how to play, records, options and a pause like the other games. A swipe on a phone answers before the finger
  lifts, and a stick held near its middle no longer jumps two lanes.

**In every 2D game**, a direction still held from before a menu opened no longer moves its marker.

**Pair Up:** the results came back up for a moment as the next board faded in, and a second press then could stop the game.

## 1.1.137

**WYRD: the powers in the lairs, faces you'd know, and a country worth walking.**

- **The seven powers made anew**, each shaped by us in Blender: the Warden in a whole suit of green bronze, the Drowned Wyrm rising out
  of its own coils, the Bone Tyrant and the Thorn King crowned and cloaked, the Devourer with wing cases that open on a back full
  of spores, the Rust Colossus with a furnace behind its ribs, the Sovereign of Ash with wings that burn at their ends. Rust
  Golems, Ash Knights, Imps, Wraiths and the Drowned are made the same way, and so is the Ironback you ride.
- **They move with their blows.** Each draws back for as long as the ground warns you and comes down when the blow lands, lowers its
  head before it charges, and falls when it's beaten. Their moves, their timing and how hard they hit are as they were.
- **Faces, hair and helms.** The delver and the folk of Hearthrim have a brow, a nose, eyes and ears, the four cuts of hair as real
  hair (a tail and a braid that hang), beards, hoods, and a helm of its own shape for each tier.
- **Six kinds of tree and eight houses.** Firs in ragged skirts, scarred birches, rowans with lit berries, bent blackthorn,
  ironbark and the wound pale wyrdwood; cottages with tiled roofs and flower boxes, log houses under turf, reed roofs on stilts over
  the marsh, slate, charred board and iron, and the violet roofs of the Greywyrd. Windows are lit.
- **Fixed: the powers fight back.** Since 1.1.82, a power struck between two of its moves stopped for good: it stood there until it was
  beaten. It goes on fighting now, so the lairs are harder than they have been.
- **Fixed.** A charge's red strip now follows the ground: a rise in the floor could hide part of it. And the Drowned Wyrm, beaten just as
  it surfaced, comes up to fall instead of staying under the floor. Changing the picture
  between its light and full looks in a lair changes the bodies in it too.
- A Pi, and anything as slow, keeps its own plain trees, houses, faces and bodies. It has the new Wyrm and Devourer.

## 1.1.136

**Neon Brawler: blows that flow, and a city with its lights on.** The sixth game of the round.

- **One move into the next.** A blow that lands can go straight into a jump, or a full meter's special. Each blow of a chain
  goes the way you're holding. A jump kick hits for as long as it's out (it had one instant), and the running lunge lunges:
  both go through everyone in the way, once each.
- **Weight.** A star where the blow lands, the one who's hit shudders, a hard fall bounces, and a foe thrown at the edge of the
  screen comes back off it instead of leaving.
- **Fair fights.** A foe hit in the middle of its attack gives up its turn; it used to keep it, and the others stood and
  waited. A ! shows over a foe before it strikes, red when it's a heavy one.
- **The beaten stay beaten.** A drone knocked out of the air never fell: it followed you and went on zapping, and nothing could
  touch it. A foe finished off by a knee stood frozen where it was. Both go down now, and nobody drifts off the screen.
- **The screen in pictures.** Your fighter's face, bars whose white end shows what you just lost, the button for a full meter,
  what's in your hand and how long it will last, a count of blows with the time left for the next. A foe you've hit shows
  what it has left, and the button comes up over something you can pick up.
- **No more hitches in Void Drifter.** Every kind of ship was painted, all round, the moment it first came: on a slow box the
  fight stood still for up to a third of a second, and the hangar took longer to open. They're painted a little at a time
  now, before they're needed. A ship you've just won shows in its colours in the hangar at once.
- **The city**, on boxes that can (the box picks by how fast it draws). The wet road gives back the signs, the lamps and the
  people. Every sign glows in its own colour, and one in four flickers. Steam rises from the drains and the stalls,
  searchlights sweep behind the tower, the foundry burns behind the docks, and station lights cross the train.

Stages, foes, records and how hard each blow hits are as they were.

Our tests and game tools clean up after the browser they open: on a Mac, Chrome left an empty folder behind every time.

## 1.1.135

**Sky Hop, made again.** The fifth game of the round, and the one that needed it most. Still a frog that can't stop
bouncing, and your best height is still there.

- **Five skies to climb through**: the meadow with its hills and flowers, the treetops, the clouds at sundown, a storm, and
  the stars, each with its own light and its own ground to land on. The land falls away under you as you go.
- **Something to do in the air.** Stars fill up to three hops: press A in the air to spend one, which saves many a fall.
  Down or B dives, for a harder landing and a higher bounce.
- **The sky is alive.** Clouds and cracked stones hold once and come back a moment later, mushrooms throw you, some platforms slide, a balloon carries
  you a while. Birds are shown at the edge before they come: land on one and you're thrown up, fly into one and you're
  dizzy. In the storm, lightning shows where it will strike a second before.
- **It gets harder as you climb**, and there's always a way up. The frog answers the stick in a tenth of a
  second, and a toe on the edge counts.
- **Your best is a flag in the sky**, with your climb down the right side. A menu, how to play, records, options and a
  pause, as the other games have.
- The Arcade's page shows the best height as the game does (it showed ten times as much).
- **New card pictures** for Sky Hop, Shadow Heist, Micro Drifters and Ironmaw, as they look now.

## 1.1.134

**Micro Drifters: a drift you can hear, and light on the road.** The fourth game of the round.

- **The drift talks back.** Each step of its charge has a note and a tap in the controller, and the bar shows where the
  steps are. Let go a hair early and it still counts as the next one. The boost kicks, and on boxes that
  can the car leaves its shape behind.
- **Weight.** A hard knock stops the world for a blink, a landing thumps and throws up a ring of dust, and the screen
  shakes at last (it was asked to before, and never did; Options turns it off). The stop and the shake are for one
  player: a shared screen stays still.
- **Back on the road sooner** after a fall, by about half a second, for everyone in the race.
- **Your place jumps** when it changes, with an arrow for which way and a sound for one gained.
- **Light on the road**, on boxes that can (the box picks by how fast it draws; a Pi 3 starts on the plain look). At night each
  car carries its own headlights, neon colours the ground under it, and brakes glow red. Rain dims the day and the wet
  road gives the lights back. At sundown the lamps are on. By day clouds drift over, and water and ice catch the light.
- **Smoke and dust** are soft clouds now: grey from the tyres, gold from sand, white from snow.
- **The numbers in pictures.** A flag for the lap, a clock, a star for the best, a cup for a round won in Knockout, a red
  arrow turning back for the wrong way.

Tracks, cars, bots, records and ghosts are as they were.

## 1.1.133

**Shadow Heist: quicker hands, and moments that matter.** The third game of the round.

- **A forgives.** Pressed a moment before the loot, a switch or a lock is in reach, it still counts when it is. Kept down
  on the way to a lock or a caught partner, it starts there by itself. Pushing the stick away lets go at once (it used to
  pin you there), and a lock remembers how far it's been picked.
- **RB changes the gadget**, as How to play always said (it only made you run). A gentle push sneaks at a sneak's full
  speed. A jammer isn't spent where there's no camera.
- **You see what A will do.** The button floats over the thing in reach with a hand, a lock, a lamp or a pair of cuffs.
- **Being seen and being caught are moments now.** The world stops for a blink, the controller shakes, the ! lands big;
  a guard's hand comes down on your shoulder before the menu does. Loot flies to you and its worth rises from it.
- **A guard's doubt shows early**, filling a small bar, where it used to stay hidden until they were a third sure.
- **Light that behaves like light**, on boxes that can: the box picks by how fast it draws, and a Pi 3 starts on
  the plain look. Lamps are warm in the manor and cold in the tower, and the dark is blue. Walls,
  doors and shelves throw shadows of their own shape. A guard's torch lights the floor it falls on and stops at what's in
  its way. Polished floors give people back faintly, and dust hangs in the lamplight. The guards see by the same rules as before.
- Carpets have a border, and floors are shaded where they meet a wall.
- **The screen in pictures.** What you came for, the clock, the coin, an eye that opens as you step into the light, your
  gadgets and picks. A guard's call for help waits while the game is paused.

Heists, records and the guards' senses are as they were.

**The Arcade's page** no longer draws itself again when the free space on the box changes by a few MB, which a recording or a
download could make happen every three seconds. On a Pi 3 that got in the way of the remote.

## 1.1.132

**WYRD: creatures and people with real shape, and stone you can see the grain of.**

- **Eleven creatures made anew**, each shaped and posed by us in Blender: the Cave Spider, the Glowbat, the Mosskin, the Mire Eel,
  the Drift Jelly, the Tomb Eye, the Gill Grub, the Lantern Eye, the Cog Drone, the Forge Salamander and the Ash Worm. Spiders walk
  on eight jointed legs, bats beat their wings, eels swim, grubs inch along; they rear back before a blow, strike, flinch, and
  fall over when they die. Pets and mounts of the same kinds have them too.
- **People with bodies**: the delver, the folk of Hearthrim, Bonewalkers, the Drowned and the rest have shoulders, sleeves, a belt
  and a tunic, tall boots and round toes in place of boxes. What you wear still shows on them.
- **Stone, lamps and shine.** Where there's room for it (a computer's graphics, a picture 720 lines tall or more), light is
  worked out for every point of the picture: flagstones have edges and grain, crystals, lamps, blows and spells light the walls
  round them, and wet floors shine. It's in Graphics, **Stone, lamps and shine**, and can be turned off.
- **Halls with something in them**: broken rocks, arching ferns, coral, ribs in the dust, tall caps and black glass spikes, where
  there were cones and flat leaves.
- **Smooth ground under the Maw** on every machine, in place of flat facets, for no more work.
- A Pi, and anything as slow, keeps the plain look and the light bodies, as they were. Phones and small pictures go without the
  new stone and lamps.
- For makers, Low3D has `Model` (models made elsewhere, with their movements), `Lamps`, `GL.deep` and `Kit.relief`; `ENGINE.md`
  tells how, and `tools/blender/` has everything WYRD's models are made with.

## 1.1.131

**Ironmaw: hits that land.** The second game of the round.

- **Creatures feel it.** A hit lights up the whole creature, throws it back (the light ones further, the great ones not at
  all) and is heard: a thud in flesh, a clank on a machine, a ring off a plate or a closed core that lets little through.
  Big ones used to take most shots without a sound or a movement. A nailstorm lights them three times a second at most.
- **Presses are kept.** A shot asked for a moment before the gun is ready is fired when it is. Two presses of a bumper go
  two weapons on, where the second used to be lost, and changing weapon is a quarter quicker. After a slow gun a quick
  one is ready a quarter sooner, and going round the guns does little more harm than keeping to the best of them.
- **Weight.** Guns push the view up and let it settle (off with the screen shake), the cutter bites with a sound and a
  rumble, and the cross marks the hits of the cutter, the slag and its blast too.
- **The screen in pictures.** A heart, a shield, what the gun takes, the seven guns from the side with the empty ones dimmed.
  What you pick up is a picture and a number, a locked door shows a lock in its key's colour, and a great one has a bar (the
  Coldheart's turns cold while its core is shut). The arena shows who took down whom, and with what.
- On a phone the arena's score and messages no longer lie under the pause button or across the numbers.

Saves, best times and the bots are as they were.

## 1.1.130

**Void Drifter: guns you can feel.** The first of the games to get its own round.

- **It answers at once.** Every gun is ready when its own time is up, fired or not (after a pause the railgun's first shot
  came up to 0.7 seconds late), and swapping never fires them all at once; a quick tap is a shot; shots go where you aim while the ship is still turning; a dash
  pressed a little early goes the moment it can, and runs down to flying speed instead of stopping dead.
- **Hits have weight.** Foes are thrown back, flash in their own shape and burst the way the shot went. The guns kick and
  flash at the nose (the laser hums on as it did), a kill holds the world for a blink, a dash leaves a trail, the controller rumbles with
  the railgun and the flak, the bomb and the shield, and a boss goes up a piece at a time. The shake and the light of an explosion show at last: the
  game asked for both and drew neither.
- **The screen in pictures.** Your ship, its gun with a light for each level and the next one in the rack, ore, a bomb for
  each you carry, a light for each wave (a new one blinks, where words used to lie across the fight). Player 2 has their own. The map and the shop have pictures too, and a ring
  under the ship shows the dash coming back.
- Big rocks are round (they were cut off flat on one side), and a boss that's hit shows a lighter shade instead of flashing
  white many times a second.
- The bomb gets every foe near it (it used to miss the one after each it destroyed), and the shop says no when you can't pay.

Saves and best scores are as they were.

## 1.1.129

**The Arcade's 2D games do what the hand did.** Faults in the engine under eight of the games (Cinder Knight, Cosmic
Cascade, Micro Drifters, Neon Brawler, Pair Up, Rune Tactics, Shadow Heist and Void Drifter), and in how they seat players:

- **A stick leans.** Pushed half way it used to jump to full speed; now a car steers, a thief creeps and a ship drifts
  as far as the stick is pushed, and it's all the way from three quarters. The knight looks the way he creeps.
- **The press that chooses in a menu stays there.** The game behind it used to feel it too, so a choosing screen could
  flash past. The press that joins a second player is only a joining now: it used to choose both players' ships, cars or
  fighters as well.
- **A press made in the middle of a hit counts.** It used to grow old while the blow held the picture.
- **Each player has their own.** With one at the keyboard and one on a controller, the controller no longer moves them
  both, and a player who's down or finished doesn't steer the other. Player 1's keys count with a controller joined, and W,
  A, S and D move as well (the arrows go quiet while a controller's in use).
- **One person stays one player.** Opening Void Drifter, Shadow Heist, Micro Drifters or Neon Brawler with the remote and then
  picking up the controller used to add a second player, and leave the first standing.
- **Any controller plays a game for one**, not just the first to connect. In Rune Tactics a second controller that goes flat
  no longer locks the game: the one that's left is passed round.
- **Cosmic Cascade**: A carries on after a win (it dropped another gem), Escape and a remote's Back leave the puzzles, and
  two can play with one controller and the keyboard.
- **A small knock shows** where a game shakes its picture (Cinder Knight and Neon Brawler so far): shakes under about a
  quarter of the full one were rounded away to nothing.

## 1.1.128

**Smooth letters in the Arcade's 2D games.** Cinder Knight, Cosmic Cascade, Micro Drifters, Neon Brawler, Pair Up, Rune
Tactics, Shadow Heist and Void Drifter write their words, numbers and menus in smooth letters at up to the TV's own
sharpness, where they were blocks four pixels wide. The games' pictures are as they were, and no line has moved: each
letter is as wide as its pixel one.

- **Not on a Pi 3 yet.** It keeps the pixel letters until one has been measured with the smooth ones, and so does any
  board with 1 GB, a box with no graphics chip, and a very small window. When frames come late and the
  game's own work isn't why, the letters give way before the game's look does, and come back when it's calm.
- **Signs that were missing are there**: the dot between two words in seven of the games, the dash in Cinder Knight, the
  tick in Neon Brawler, the arrow and the × in Rune Tactics, and Shadow Heist's $. They were blank, or a "?".
- "Send a report" says how sharp a game's letters were.

## 1.1.127

**WYRD: a fight you can read, moves worth learning, and the bag beside the play.**

- **Foes that move.** Every person-shaped foe near you, and the folk of Hearthrim, now move from one stance to the next as the
  delver does; they used to jump between them. Beasts lean back, spring, bob as they run and are knocked about.
- **They take turns, and they warn.** Two come in at a time while the rest circle, looking for their moment. A blow shows on
  the ground first, the way it will go, fills out, and flashes as it's thrown: step out of it, or dodge. Keepers swing twice.
- **Warnings you can see.** Rings and arcs on the ground were drawn face down in 3D, so nobody ever saw them: bosses' cones and
  rings among them, the mark under what you're fighting, and the pink one under a keeper. They're there now.
- **A dodge at the moment.** Leave as the blow would have landed and everything about you slows for a breath; your next blow is
  sure to be a critical one, and the next dodge is ready at once.
- **Strike out of a dodge.** Attack as you come out of a roll and it carries on into a long thrust (a quick shot or bolt with a
  bow or a staff).
- **Break them, and finish them.** Every blow wears down a foe's footing, the blue line under its life. When it goes it reels,
  bosses too: walk up and strike for a finishing blow, three blows' worth, that throws back the rest and mends you a little.
- **The bow and the staff have a third blow too**: a shot that goes through three, a bolt that bursts wide.
- **Skills are thrown, not held**: each has its gathering, its strike and its follow-through, and your feet keep walking under a
  swing. The delver no longer blinks out of sight when hurt.
- **The Mire Eel is an eel**: half as long and dark, with a glowing stripe. It was seven metres of plain light that hid the fight.
- **The dock.** Your bag, what you wear, your skills and your creatures open under the map while the game goes on (Select on a
  pad, I on a keyboard, the small buttons under the map with a mouse, Bag on a phone). Wear a find without stopping; salvage it
  there too, and a rare one is asked about first. The full bag is still in the pause menu.
- For games made with Low3D: `Moves` takes a body from pose to pose with no jump in it, and plays a timed movement from a few
  named poses.

## 1.1.126

**The Arcade's menus, measured: words you can read from the sofa, rows a finger can hit, and a mouse that works.**
Fourteen games (WYRD has its own round), every menu and the picture in play, at a 1080p TV's size, a laptop's and a
phone's both ways round. Each line of text was measured against the pixels behind it. The games' own looks are as
they were.

- **Nothing in Halogen, Tidewing and Ironmaw is written smaller than 23 px on a 1080p TV.** A race's card, the cars'
  figures, "This box" and the notes under a level were 16 to 22 px. On a phone on its side the smallest was about
  6 px and is 12.
- **Menus on a phone have rows for a finger.** They were 17 to 25 px high; most are now 42 to 44. A long title menu
  stands in two columns, and so do the options in the 3D games. What can't fit stays smaller: Pair Up's twelve boards
  are 22 px a row.
- **A mouse works.** On a computer, moving over a menu chooses and a click picks, in the eight games on Low2D; a click
  also turns Pair Up's cards, works Gloamwell's main menus and starts Neon Dodge and Sky Hop.
- **Gloamwell: the faint words can be read** (2.1:1 against their background, now 4.6:1 or more), the first task and
  the button names in the village have a shadow behind them, the numbers on the health and wick bars a dark edge (white on
  the wick's amber was 2.0:1), and the screen where you choose a class no longer writes
  one line over another. It now shows the level the third skill comes at, which used to be cut off.
- **Less motion where it's asked for.** On a device set to reduce motion, the screen's shake is off to start with (and
  Ironmaw's head bob). A choice already made is kept. Halogen and Tidewing have a Camera shake option, which they
  lacked.
- **On a touch screen the 3D games' menus no longer list a controller's buttons**, and the pause button no longer
  covers a tab of Gloamwell's gear.

Measured in Chrome on a Mac, not on a TV across a room, a Pi or a real phone. Held upright, a phone still shows the
menus very small, and the line under the picture still asks for it to be turned.

## 1.1.125

**WYRD, made over: a fight that flows, and a screen you read at a glance.**

- **The dodge always answers.** The space bar (B on a pad) breaks out of a swing at any moment of it; before, it was
  ignored for most of one. With a direction it's a roll that way, right over and up into a run; standing still it's a
  quick hop back from what's faced, eyes still on it, where it used to roll you forward into it.
- **Blows follow on.** Three in a row: across, back the other way, and a heavy one down that breaks an ordinary foe's stride
  (an axe comes down each time). A press a moment too soon is kept, not lost; a skill comes straight out of a swing once it has
  landed; the delver steps in to reach, and can move while swinging.
- **Hits have weight.** The blow and what it hits hang for a moment, the eye is knocked along with it, the blade leaves a
  crescent of light, and what's struck gives. None of it changes what a blow is worth: the heavy one takes as much longer as
  it hits harder.
- **The HUD in pictures.** A round map, slim bars, your level in a ring that fills, and round buttons for the draught, the two
  skills and the dodge, each with a picture, its key, and a dial while it's not ready. The purse and the pack show in town and
  when they change. The screen's edges redden when you're hurt.
- **The bag in pictures.** What was thirty boxes of words is a picture a piece, in its rarity's colour; the one you're on is
  set out beside them, line by line, with what you wear. Skills are six rings; prices are a coin and a spool.
- **One look.** Smooth lettering (Instrument Sans, Sofa's own), said rather than shouted, in the game and its menus, on a TV
  and in the hand. In a menu the space bar says yes; it used to mean back.
- For games made with Low3D: `lettering: { face, weight }` writes the HUD in a font the page has, still in one draw call, and
  `UI` has round-cornered blocks, rings, dials, fades and glows. A `Slots` cell can show a picture (`icon`).

## 1.1.124

**Weaving comes to WYRD, and WYRD can be left on.** A sixth skill, to 75 like the others, worked at the Loom in
Hearthrim's square; and a round spent on what the game keeps in memory when it's played, or left, for a long time.

- **Fibre and six cloths.** Picking a herb also strips its stalks for fibre, once its cloth is within your Weaving: two
  fibre make a cloth at the Loom. Mosswool, kelplinen, gravelace, sporedown, cinderfelt and ashlace, one from each kind
  of herb. Neither fibre nor cloth takes room in the pack.
- **What cloth is for.** Sew your pack larger, six sizes of 6 each (40 to 76), and line a helm, chest piece, gloves or
  boots for 5 to 40 more life each.
- **Finds can be unpicked.** At the Loom a piece from the bag comes apart into cloth of its tier, its thread and its
  gems, and teaches Weaving. The anvil still salvages for bars and Smithing: which is yours to choose.
- **The Loom does more as you learn it.** From 15 a piece can be rewoven round its best power, which stays; from 30
  reweaving and tying knots take one thread fewer; from 45 a set piece can be woven into another piece of its set; from
  60 one cloth in four comes off as two. At 75: the Weftkeeper's Mantle and the Loomstave, and one piece of work in four
  takes no thread.
- **People at the Loom.** The delver throws a shuttle wound with the cloth's own colour, and the town's weaver works at
  her loom instead of standing beside it. Hoods are open now, with a face inside.
- **The menus answer to a mouse and a finger.** WYRD is played by pointing and clicking on a computer, but its menus
  took no mouse: now the row under it is chosen and a click takes it, the hint's buttons can be pressed, and the wheel
  or a finger scrolls a long shop. The other Low3D games' menus take a mouse as well.
- **Words that can be read.** Nothing in WYRD's menus is under 23 px on a TV (some were 14), a chosen row is always dark on
  light (one with a colour of its own was written in that colour: green on green, at worst), and in the hand every row
  is at least 44 px high (they were 11 to 22). The bag is laid out again: the whole of it clear of the screen's edges,
  each piece by what it is, its card and your figures side by side.
- **Made to be left on.** What the game no longer needs is let go: the bodies of foes not seen for three minutes, the
  buffers each new place made for its sparks, finds left lying far off for ten minutes or, past eighty at once, the
  oldest (a Legendary, a set piece and mastery gear stay). The stash stops at 40 for what the anvil makes too. Over 136
  minutes of play sped up, what WYRD held in the graphics chip's memory went from 13 MB to 40 before, and stays between
  5 and 9 now. A menu nobody touches for two minutes rests (the page's work went from 8% of its time to under 2%), a
  delver left standing for five is given the pause menu, and the sound stops ten minutes into a rest. Any button wakes
  it. Asked for less movement by the computer's own setting, the picture no longer shakes.
- For whoever works on it: `tools/wyrd-soak.mjs` plays WYRD round after round and says what still grows.

## 1.1.123

**Sofa Shield's own page, worked with the remote: it says what is so, and the remote stays where you left it.** The
same kind of pass as 1.1.122, over Shield's switch, its page in Settings, its place in the top bar and on the Sofa bar.

- **The remote keeps its place.** Pressing the switch, **Let through** or **Keep out again** sent the remote back to
  the list on the left. It stays on the switch now; a site kept out again takes you to the next one, and an app let
  through to its own **Keep out again**.
- **"On" is said once it is on.** Switched on, the box first gets its list; meanwhile the page said "Off", the switch
  showed on, and the message said ads were being kept out. Now: "Switching on…", then "On" with how many sites, and
  the message comes then. "Switching off…" shows at the press too, and an impatient second press no longer switches it
  back. (Off while its list is still on its way works at once, as before.)
- **What you type stays.** While the list was on its way the page was drawn again every few seconds, and a site's name
  being typed was lost. Only the lines that change are written now.
- **What's wrong is said beside the field**, in place of a message that was gone in three seconds, and the name stays
  there to put right. A switch that didn't work shows how it really is and says so.
- **Down at the end of a Settings page shows the rest of it.** It went out to the list on the left and on through the
  other settings, so the last card here ("Its list") could not be reached with a remote.
- **The top bar and the Browser page follow the switch.** The number of sites kept out stayed in the top bar after
  Shield was switched off, until the box's next start. The Sofa bar over a page that was open already said "Shield on"
  as well; now it says how it is each time it opens, in the size of the words beside it, and says where to let a site
  through when one doesn't work.
- **A switch that is off can be seen.** Its shape was 1.3:1 to 1.6:1 against the card in the four themes; with an
  outline it is 5.7:1 to 7.3:1 (the weekly update's switch too). A field's example text went from the browser's grey
  to the page's own.

## 1.1.122

**The box's screens, measured: a ring on the app you're on, nothing written too small for a TV, and phone buttons a
thumb can hit.** One pass over Home, its Settings and the phone remote with a ruler instead of an eye: every run of
text against the pixels behind it, every thing the remote can land on with and without the focus, every button on
the phone page. What failed and had a plain fix is fixed here; nothing is restyled.

- **The app the remote is on has a ring in the full look too.** On a Pi 4 or 5 and on a PC, Home's own apps (Sofa,
  Live TV, Browser, App Store, Games, Files, Settings) showed the one in focus only by a small lift and a brighter
  name: their icons are pictures with nothing behind them and take no ring. The ring now goes round the tile, where
  the Pi 3's look already puts it. Measured as the pixels that change by 3:1 or more against a line two points thick
  all round: 0.41 to 0.44 of that line before, 1.84 to 1.94 after, in all four themes.
- **Nothing is written smaller than 23 px on a 1080p TV.** 212 of the 2,211 runs of text on the screens measured
  were under it (the smallest 18 px): "On Home" and "DRM" in the Store, "3D" and "2D" on a game's picture, a game's
  line under its name, a site's address, the clock's AM and PM, the "OK" beside a hint, the tags on the credits.
  Eighteen sizes in Home's styles are now .72rem; none is under it.
- **"On Home" in the Store can be read.** An app that is on Home already was dimmed as a whole, its label with it
  (3.4:1 to 4.8:1 by theme). The label now stays at full strength: 7.1:1 or more in Terminal, Pirate and Sofa, and
  5.2:1 in Street on its deeper pink (next).
- **In Street, white words sit on a deeper pink.** White on Street's pink (#FF2E88) is 3.5:1, and words need 4.5:1:
  the tab in focus, Start, "Easiest", a setup step's number, a game's first chip. What carries words is now #DE1A72,
  the pink the web app uses under its white words, and each of those reads 4.7:1. The bright pink stays on the mark,
  the rings, the lines, the bars and the glow. Terminal, Pirate and Sofa are as they were: their fill is their own
  accent, and the Store in each is the same pixel for pixel.
- **The same on the phone remote and in the box's Music.** On the phone, Connect, Join and OK while it is pressed
  go from 3.5:1 to 4.7:1, and the word under the Home key from 2.9:1 to 4.7:1 (it was a fainter white, and is now
  the key's own). In Music, "Get a code" and an album's Play go from 3.5:1 to 4.7:1 in Street; in Terminal, Pirate
  and Sofa both screens are the same pixel for pixel.
- **The phone remote: every button is 44 px or more each way.** Twelve were under: the power button (40), the Home
  Screen tip's close (33 by 39), Hide beside a Wi-Fi's key (38 high), "Something wrong? Send a report" (18 high),
  and on the controller the four small round buttons (42), LB and RB (40 high) and LS and RS (40). 41 buttons and
  fields measured after, the smallest side 44.
- **On a short phone the remote's last line is no longer under the tabs.** "TV stuck on one colour? Hold Home for 4
  seconds" ran under the tab bar by 28 px on a 375 by 667 phone, 35 px at 360 by 640 (all of it) and 13 px at 320 by
  568, and at the first two the pad ran up over the top bar. The pad gives up some of its size on a phone 700 px
  tall or less (307 to 240 px across at 375 by 667), and everything fits at all three with 6 px or more to spare.
- **On the phone's controller, MOVE and LOOK can be read** (1.7:1 before, 4.7:1 now), the words under Back, Home and
  Menu are 12 px (10.5), the code field and the typing field have names for a screen reader, and "reduce motion"
  stills what is drawn after an element as well as before it.

**Measured on:** Chrome 159 on a Mac at 1920 by 1080 with the box's own fonts, the four themes, eighteen screens
(Home, Store, Games, Files, Browser, Sofa, the setup's first step, credits, TV tracking and the nine Settings
panes), the full look and the Pi 3's; the phone page at a true 375 by 812, and for sideways scroll at 320, 375 and
768 (none), and for what fits at 375 by 667, 360 by 640 and 320 by 568, with the controller also at 667 by 375 and
568 by 320. Games in its three looks, Classic Home and the top bar with music playing were pictured before and
after at 1920 and at 1280 by 720: no label is cut off or runs outside its tile. Not on a TV across a room, and not
on a Pi.

**Checks:** `tests/test_box_ui_pass.py`, 17: thirteen read the styles, four open Home and the phone page in a real
browser. Fifteen fail on the version before this one.

**Left as it is, with the numbers:** Over a bright part of a game's picture the clock's "PM" and one top tab drop
to between 2.9:1 and 4.1:1 at their worst spot. In the Sofa theme a TV maker's second line is 3.9:1 while its tile is in focus. The tick on a
setup step that is done is 3.9:1 in Pirate and 3.6:1 in Sofa (a tick, not a word; 9.3:1 in Street). An app with no
icon of its own shows a white letter on a glossy tile: 4:1 to 5:1 over most of it, 1.4:1 where the gloss is. On
the phone the five tab names and the controller's LS, RS, MOVE and LOOK are 11 px, and three grey labels are under
4.5:1 at their worst spot (the pad's hint 4.2, "Back" 3.7, RB 4.5). Not measured: the time from a press to the
screen (a Mac is not a Pi), the Wi-Fi and Bluetooth lists with entries in them, the on-screen keyboard, the sheets
(the phone's code, a question before something is removed), the disc and sleep screens, the setup's later steps,
the phone page's Wi-Fi list with networks in it, the page that looks for Sofa on the network, the short
phones' fit with an Android phone's own font (measured with a Mac's), and the places that take Street's deeper
pink by the same rule but were on no screen measured (the keyboard's Done key, the path in Files, a server's
letter, the disc screen's buttons, Music's round play button, and the phone controller's keys while pressed).

## 1.1.121

**Games left on.** A game you leave without closing goes quiet: switch to another tab, or lock the phone, and its
music and engine sounds stop with it, then come back when you do. They used to play on. All fifteen games do this.

- **Gloamwell** also pauses when you look away, so you don't come back to a fight already going. (It saved then
  already, and still does.)

**For those who make games**: Low3D's `Synth` does this for you; a page with a sound context of its own needs one line
(Neon Dodge's). The play check, `tools/games-play.mjs`, can leave a game running (`--mins 40 --as play,title,pause,hidden`)
and says what grows: script memory, sound nodes, WebGL buffers and textures, what's kept on the box. It also takes the
second controller away and checks that it comes back as the same player.

## 1.1.120

**The mini player, over whatever is in front.** Music an app plays has carried on behind the browser, Sofa and the
games since 1.1.70, but its buttons were on Home and the phone only: over anything else a new track was a line of
words, and Play/Pause on the remote did nothing for the music. The owner asked for a small player that stays with
the music everywhere.

- **A card for a new track,** at the top right over the page in front: the cover, the track and who it's by, and how
  far in. Four seconds, then gone. It takes nothing from the remote or from the page under it.
- **The remote's music keys reach the music.** Play/Pause, Next and Previous (Rewind and Fast Forward on a remote
  without those, as a Fire TV's) go to the app playing behind the page, and the card shows what the press did. A page
  that uses those keys itself keeps them: Sofa's own player, a site playing a video or a long programme, a game.
  In the box's own games they are always the game's: a controller's X and bumpers arrive as those keys. On any
  other page a controller's X pauses and plays the music, and its bumpers change the track.
- **From the Sofa bar.** While something plays, the bar (Menu) has **What's playing** next to Home. OK opens the card
  with the remote: left and right change the track, OK pauses or plays, up opens the app, Back closes. A new track
  said meanwhile leaves the remote with the card, and an answer that lands after Back doesn't take it again.
- **Paused music is still there.** An app paused from the card goes to sleep like any app behind the page in front.
  The box keeps what it had paused, and Play wakes it. Before, a paused app asleep was gone from the mini player
  (Home's and the phone's too) until it was opened again, and a small box closed it with the other apps left
  behind after half a minute. Now it stays ten minutes after the last press of its buttons, unless memory runs
  short or a game takes the box.
- **The app that plays isn't the one closed to make room.** Opening one page more than the box holds closed the
  oldest, even when that was the music. Now the oldest that isn't playing goes.
- **Three looks, following Home's icons** (Settings → Home screen → Icons): Glossy and the apps' own, Sticker and
  Drawn, Phosphor and Pixel each have theirs. On a small box (the light look) the card has no shadow and doesn't
  slide.
- **What it costs.** Nothing of it is in a page until there's music to say. The card is made at its first showing,
  in the box's own corner of the page, closed to the site and with its own style sheet: a site's styles and content
  policy don't reach it, and a site that refuses the cover gets a note in its place. One cover at a time, the small
  one, let go when the card goes. No timers while it's away, and no look at the music beyond the one every five
  seconds that 1.1.70 has.
- **Measured** with the box's agent and Chrome on a Mac (an M4, not a Pi): 835 presses and track changes in 25
  minutes (new tracks, the remote's keys, the bar's card). The page under the card ended with what it began with:
  95 nodes at rest before and 94 after, 15 listeners both times. Its script memory went from 0.96 to 1.06 MB, the
  stand-in page's own record of the keys it got among it. The agent's memory didn't rise. `SOFA_SOAK_MIN=25` with
  `tests/test_box_now_card.py` runs it again.
- **Not yet:** over a game that runs outside the browser the phone remote still has the buttons, and Play/Pause
  with a music site itself in front is that site's to answer.
- **Not on a Pi yet.** Tried with the box's agent and Chrome on a Mac (`tests/test_box_now_card.py`) against a
  stand-in music app: not with Edge Music itself, a TV's own remote (CEC) or a Fire TV remote's keys.

## 1.1.119

**Sofa Shield: off means off, and it stays tidy for years.**

- **Switched off while its weekly update was fetching**, the update put it back on a moment later. Off now wins, and
  takes effect straight away instead of waiting for a list on its way. A box this already happened to puts itself
  right at its next weekly update.
- Letting a site through no longer waits for a list on its way either.
- **An old list is fetched again.** If the box was offline when the weekly update came, it waited another week. Now a
  list more than eight days old is asked for every six hours until it comes.
- **Switched off at the wall half way through an update**, the box has its old hosts file or its new one, never half. A full
  card leaves the old one too.
- An update that's cut short leaves nothing for long, one that fetches nothing writes nothing to the card, and a list
  far too long (over 60,000 sites; it's about 19,000) is left alone, because every program on the box reads all of it.

## 1.1.117

**WYRD's people, with faces, hands and the work in them; and sets of three.** The delver and the bare-headed folk
of Hearthrim have round heads a little larger than before, with eyes, brows, a nose and a mouth, ears, and hands
with a thumb that close round what they hold. What's worn shows on the body by its shape, not only its colour, and
every job has its own tool and its own swing.

- **Four hair cuts:** cropped, tied back, a braid and shaggy. A new delver chooses one ("Cut", beside the hair's
  colour); one made before gets a cut from their name and keeps it.
- **Armour you can tell apart from across the square.** A helm goes from a leather cap to an iron cap with a nose
  guard, a half-helm, a crested one, one with swept fins, and a closed helm with a plume. A chest piece goes from a
  quilted jerkin to mail, shoulder caps, a breastplate with pauldrons, plates over the hips and a short cloak. Gloves
  gain cuffs and knuckle plates, and boots become greaves with knee guards. From Rare up each piece has a trim in its
  rarity's colour (on a Legendary, most of it faintly alight), and a charm hangs at the chest.
- **A tool for every job.** A pick for the rock, a hatchet for trees (a woodcutter's side swing), a hammer and tongs
  at the furnace and the anvil, a flint struck kneeling to light a fire, and a sickle for herbs. The weapon is slung
  across the back while the work goes on. Binding a creature is done with both hands raised to the kinstone, and
  forging or tempering at the anvil is followed by two blows of the hammer. The town's smith hammers at his anvil,
  and the herbalist kneels now and then to cut.
- **Sets of three.** Five sets, each three pieces with a colour of their own: the Kilnwarden's, the Thornwalker's,
  the Seamfinder's, the Threadseer's and the Emberwright's. Two worn give one power, all three give two more. From
  level 10 up, set pieces come from elites (about 1 elite in 12), the powers of the lairs, chests, and now and then
  any foe. The card names the set, its pieces (those worn ticked) and what each bonus gives.
- **A column of light over what drops,** in the find's colour and taller the rarer it is: a Rare stands about 4 m
  high, an Epic 6 and a Legendary or a set piece 9, so a good find is seen from across a clearing. In the 2D picture
  every drop now has its colour too.
- **Salvage gives back to the skills.** Breaking down a Rare or better gives wyrd thread (one more for each knot tied
  in it at the Loom; nothing for what was forged at the anvil), and at the anvil it teaches Smithing as well.
- **Gems you can see.** A gem found in the rock shows on its face, then flies to the delver. The item card marks
  each gem set in a piece in its own colour, and the bag's squares show a dot for each knot, filled or empty.
- **Lighter on the box.** A body is made pose by pose as it's first shown rather than all at once, and the delver's
  plain look needs none of them: six changes of gear made 162 meshes before, and now about one each. In 2D, rolling,
  being hit, cheering, roaring and riding each have their own picture at last.

For makers: Low3D has a round `ball` with soft shading, a hand with a thumb (`Kit.hand`, open or gripping, with a
gauntlet's cuff) and a face (`Kit.face`: eyes, brows, nose, mouth, beard), all safe on a rigged body; the bag's
`Slots` can show coloured dots in a square. Sofa Maker's bodies screen shows the delver too: with nothing worn, in
armour of tiers 1 to 5, and at work.

## 1.1.116

**No "new user name?" questions at a card's first start.** Raspberry Pi OS has its own first-start questions (a
keyboard layout, then a new user name and password), and our cards switch them off. On a new card they switched
themselves back on: systemd's first start turns on every service nothing says to keep off. They change the screen to
their own and wait for a keyboard, and while they wait the box can't install anything, so an update stopped at its
first step and waited.

- A new card keeps them off from its first start.
- A box that already has them waiting stops them when it updates, before the update installs anything, and they
  stay off. The TV goes back to Sofa's screen.

## 1.1.115

**WYRD's world painted stroke by stroke, and orders one after another.** Each flat face of the houses, the rocks,
the cobbles and the riftgates now has a tone of its own, a little lighter or darker, warmer or cooler than the one
beside it, as if each were a stroke of paint. The delver and everyone in the world are lit as softly as the land
round them. Nothing more is drawn, on any rung.

- **Orders one after another.** Hold Shift as you click and the order waits for the one before it: fell this tree,
  then that one, then walk home ("Then: …" says what's next). Alt or Ctrl with a click on the ground fights your way
  there, taking on every foe that comes near on the road; both are in the right-click menu as well ("Fight your way
  here", "Walk here after"). Moving with the keys or a stick ends the orders, and so does leaving the place they
  were given in.
- **A long press on a phone.** Holding a finger still on a tree, a rock, a foe or the ground for half a second
  opens the menu of what can be done there, even where the drawn stick would start.
- **What the pointer is on stays true** when the world moves under a still mouse (a tree felled, a foe walking up),
  and the name goes when the pointer leaves the window.
- **Gems from the rock.** Mining now and then turns up a gem with the ore: Emberstone (damage), Rootstone (life),
  Wardstone (armour), Galestone (attack speed) and Starstone (critical chance), about 1 in 100 ores at the start and
  up to 1 in 17 for a master on the richest rock. Three of a grade (rough, cut, bright) cut into one of the next at
  the anvil, for Smithing. Found pieces come with thread-knots (more on rarer ones; none on rings and charms), the
  Loom ties more, and the anvil sets a gem in an empty knot. Salvaging a piece gives its gems back. Old saves carry
  on as they were.
- **A choice that can't be made yet says why**: at the anvil, the furnace or a kinstone, a row you can't afford now
  names the level or the bars it wants, where before it showed nothing.

**For those who make games**: Low3D's `L.facet` paints each face its own tone (baked, no cost a frame), and
`g3.light({wrap})` gives what moves the same soft wrap as the baked world. `Pointer` makes a touch held still the right
button (`touch: true`) and tells `hover` again while the mouse rests (`again`). pad.js's `onTap(fn, {hold: true})`
hears a hold, even where the stick or the look would start. `tools/arcade-stamp.py` gives the arcade's copy of each
page the shared scripts by what's in them, so a web cache can't hand a new page an old engine.

## 1.1.114

**The small games on a phone.** Neon Dodge, Sky Hop and Gloamwell fit a phone held upright: the picture ran off the
right edge, and the line that says to turn the phone was cut off.

- **Neon Dodge:** ◀ and ▶ are in the two bottom corners, beside the road, where the four-way pad covered its left
  edge; A is over ▶. A tap or a swipe to either side still changes lane. The best score is in whole points (it showed
  as 20.9719999).
- **Sky Hop:** the tilt line is inside the title's panel (and the game over one), not over the platforms, and the
  title's "DON'T" has its apostrophe.

**For those who make games**: pad.js's touch layout takes `stick: "lr"`, ◀ and ▶ in the bottom corners and the
buttons over ▶, for a game that only steers left and right and keeps the middle of the picture for its road.

## 1.1.113

**WYRD in high summer.** The game has a look of its own now: a warm sun in a blue sky, the land green and gold,
soft shading that reaches round each shape, and brushwork in the light, as if painted by hand. The square's stones are
warm cobbles, and the riftgates are weathered stone with a blue line. The Maw underground keeps its own dark.

- The same on every box: nothing more is drawn, on any rung, only the colours change. On the lighter look (a Pi) the
  air begins past your delver, so the ground near you stays clear and bright.
- **Tap to walk and act.** On a phone or a tablet, a tap that misses the drawn controls walks there, or walks up to
  the tree, rock or foe tapped and works it or fights it, whatever the Controls option says.
- **What the pointer is on.** With a mouse, resting on a tree, a rock, a foe or a well names it by the pointer
  ("Fell fir", "Attack" and the foe's name, or the level a skill needs) and the pointer becomes a hand.

**For those who make games**: Low3D's `Pointer` takes taps off the drawn controls as clicks (`touch: true`) and says
where a mouse rests (`hover`). The maker asks about point and click with the other controls, names the parts to use,
and warns that a box game needs a controller too.

## 1.1.112

**WYRD: three ways to play, and a Graphics screen.**

- **Point and click.** Click the ground and your delver walks there, round walls and houses, never through
  them. Click a tree, a rock or a foe to walk up to it and start working or fighting. The right
  button gives a small menu for what's there: the action, Walk here, Look and Cancel. Dragging still turns the camera.
- **Three ways to play**, in Options → Controls:
  - Point and click.
  - Keys or a controller, as before.
  - Both: move with the keys or the stick and click to act.

  "Suited to this screen" picks pointing on a computer with a mouse and a controller on the box. Taps on a phone
  work as they did.
- **Graphics**, a screen of its own under Options:
  - a preset: Auto (tuned to this box, as before), Low, Medium, High, Ultra or Flat;
  - then each part on its own: how far you see, grass, shadows of what moves, glow, the colour grade, wind in the
    trees, and pixels.

  A preset holds the game at that rung, and the box still steps down from it if frames run late. Each switch only
  takes away from what a rung draws, so a Pi keeps its frame rate whatever is chosen. The line under the list says
  what's being drawn now. A save's old Look (rich or light) becomes High or Low.

**For those who make games**: Low3D has parts for a game played by pointing. `Pointer` tells a click from a drag,
`Pick.ground` and `Pick.thing` find what's under a point of the picture, `Route` finds a way round what's in the
way, and `Popup` is a small menu at the pointer. `PRESETS` gives a rung for each word a graphics screen uses.
`Mesh.light` can give a painted look at no cost a frame: light that wraps round a shape, and a brushwork mottle that
leans warm or cool. With these off, the light is exactly as before. All of it is in `ENGINE.md`.

## 1.1.111

**Sofa Shield: a list we may carry, sites let through, and off stays off.**

- **Its list, kept to what a product may carry.** Shield has used StevenBlack's unified hosts list, and the card
  carries it. Three of the lists gathered in it don't allow that:
  - MVPS (CC BY-NC-SA 4.0);
  - Dan Pollock's someonewhocares.org (non-commercial);
  - yoyo.org (no licence given).

  Shield now keeps only the sites on StevenBlack's list that one of its other lists names too. Each of those lets a
  product carry it: StevenBlack's own, the FadeMind lists, Badd Boyz Hosts and hostsVN (MIT), AdAway (CC BY 3.0),
  tiuxo (CC BY 4.0) and minecraft-hosts (CC0). They're fetched from the same place, once a week, all or nothing
  (`boxos.SHIELD_SOURCES`, `sofa-box shield`).
  - KADhosts (CC BY-SA 4.0) is left out as well. Its sites are scams in Poland rather than ads, and it was three
    quarters of the list.
  - The list goes from 87,680 sites (2.5 MB in /etc/hosts) to about 19,000 (0.5 MB). Every name in /etc/hosts is
    read again at every lookup the box makes outside the browser, and the Pi 3 has 1 GB.
  - The big ad and tracker networks are all still there: 47 of the 50 we checked, against 47 before (Google's ads
    and analytics, Amazon's ads, Criteo, Taboola, Outbrain, AppNexus, Moat, comScore and others).
  - Settings → This box → Credits names each list and its licence.
- **Sites let through.** When an app or a sign-in doesn't work with Shield on, Settings → Sofa Shield lets its site
  through: Shield then leaves that site, and everything under it, alone everywhere on the box.
  - Home's apps are there to pick with one press each, or type any site.
  - **Keep out again** puts a site back.
  - `shield-allow.txt` holds the names always let through, each with why: the box's own (GitHub, where its
    updates and Shield's list come from).
- **Off stays off.** Updating the box ran the installer, and the installer switched Shield back on whenever its
  block wasn't in /etc/hosts: a box switched off came back on with every update. The helper now remembers the switch,
  and the box's agent keeps Shield to what Settings says.
- **When its list doesn't come.** A box started with no network had Shield "on" in Settings but nothing kept out,
  and its weekly update never tried again (it only ran when the block was there). The box now tries every hour
  until the list comes. A failed weekly update keeps the list it has, and one that looks wrong is never written.
- **What it shows is what is.** Settings, the Browser's start page and the Sofa bar now show Shield as it is in
  /etc/hosts, not as the switch was left. Settings also says the day of its list, and says when the weekly update
  hasn't come lately. The box reads only the block's first line, and only when the file has changed, not the whole
  list each time the Sofa bar asks.
- **Tested:** `tests/test_box_shield.py`. The helper runs for real on lists served from a folder: the licences, sites
  let through, nothing but a name ever taken from Settings, all or nothing, off staying off, and a box from before.
  Also the agent's API, the installer, the credits, and Settings → Sofa Shield in Chromium (on GitHub's machines).
  Not yet on a Pi: the new list's first fetch and its weekly update.

## 1.1.110

**Pair Up is a whole game now.** It was sixteen cards on a page; it is now on Low2D, the box's 2D engine, like Cosmic
Cascade and Cinder Knight, with the same menus, options, pause and saves.

- **Twelve boards**, from six pairs to twenty. The later ones have **twins** (one shape in two colours: look twice)
  and **swaps** (three misses in a row and two cards face down trade places). Each board has a par: fewer turns, more
  stars, and each one cleared opens the next.
- **Two players** on one board (a pair found keeps the turn), **against the computer** (easy, normal or hard: how much
  of what it sees it remembers), and **a board of the day**, the same for everyone that day.
- Cards that turn over, a sparkle for a pair, a shake for a miss, "3 in a row". Every face is drawn by the game.
- A controller, the keys, the TV remote's arrows and OK, or taps on a phone or a tablet (the II at the top right
  pauses there). A best on the old four by four is kept, and the Games page says how many boards are cleared.

**The other games**

- **Shadow Heist**: a thief who walked on past the exit, on the map's bottom row, left the map and stopped the game.
  The map's edge is a wall now.
- **Halogen**: the line under "Free roam" ran off both sides of a TV; each line of a banner is now as big as fits.
- **Sky Hop**: the I was drawn as a J ("HEJGHT"), and the 1 and the colon were wrong.
- **On a phone held upright** the 2D games' picture ran off the right of the screen (the page was laid out wider than
  the phone). It fits now.
- When a game's own controller handling fails, `pad.js` now says so in the console, which is what "Send a report"
  keeps, instead of saying nothing.

**For those who make games**: Low2D's `turn()` draws a card, a tile or a coin turning over, and `font.fit()` (with
Low3D's `UI.fit()`) picks the biggest size at which a line still fits. The maker's 2D starting page uses it for the
game's name. `tools/games-play.mjs`, the play check, plays every game by keys, by up to four phone controllers (one
unplugged and plugged back mid-press) and by touch, at a TV's size and a phone's, and reads back what each one saved.

## 1.1.109

**The box follows its Sofa to a new address.** On 2026-11-28 the computer our home Sofa runs on lost its network
cable and carried on over Wi-Fi, with another address from the router. Sofa was fine. The box wasn't: it kept the old
address, so Sofa "wasn't answering" on the TV until someone typed the new one, and Where's your Sofa hid the same
Sofa at its new address as one already on the list.

- **Now the box finds it again by itself.** A Sofa at home whose address stops answering twice in a row (about two
  minutes, or seconds while its page is on the TV saying it isn't answering) is looked for by Sofa's own id, with
  Bonjour and SSDP as at the setup. Where it answers now, its entry moves there.
- **You stay signed in.** The entry keeps its place on the box (`<id>.localhost`), and with it the sign-in, settings
  and history the box's browser keeps for that Sofa. The page on the TV comes back by itself.
- **Only the same Sofa, and only at home.** It never moves to another Sofa (the id must match), never to an address
  outside the home network, and never while the old address still answers as that Sofa. A computer asleep for the
  night is looked for at once, then every fifth look (about every five minutes), so it costs the Pi next to nothing.
- A Sofa added before Sofa said its id learns it the first time it answers, so it can be followed too.
- Tried with Sofa itself (`tests/test_box_follow_sofa.py`): signed in through the box, Sofa stopped and started again
  on another port with the same data, and the box followed it and was still signed in. Not on a Pi yet, and not with
  a real computer changing its address.

**The check and the report name the Sofa you use.** Report PCZ2UC (a Pi 3 B+ on 1.1.104) said "Sofa: none chosen",
and `sofa-box check` said "hasn't found Sofa yet", while Sofa from the list was open on the TV. Both read only the
single Sofa setting of the first boxes. They name the Sofa the box opens with now (or the one last opened) and say
whether it answers; the report lists each server added, and any Sofa followed to a new address.

**A phone's controller counts from its first press.** The controller daemon looked for new controllers every 3
seconds, so on Home a phone's first presses could go unheard (1.1.108 said so). Now the kernel tells it when an input
device arrives or udev gives it to the box's user (inotify on `/dev/input`), and it takes the controller at once. A USB
controller plugged in, or a Bluetooth one waking, is taken at once too. The looks every 3 seconds go on, for anything
this misses.

- **Measured** on a Debian 13 stand-in (an arm64 VM, real uhid devices made by `boxpad.py`, the daemon as an ordinary
  user in the input group, as on the box), from a phone's controller being made to its A reaching Home as OK:
  median 0.27 s and 0.81 s in two runs of ten, against 2.3 s and 2.8 s before. With the daemon as root (no wait for
  udev) the daemon itself took the controller 25 to 890 ms after it was made. The slow ones left (up to 5 s, before as
  now) waited on that VM's udev to hand the device over; how long a Pi's udev takes hasn't been measured.
- `tests/test_box_pad_arrives.py`; not on a Pi or with a real phone yet.

## 1.1.108

**A phone is a game controller.** The phone remote has a fifth tab, **Controller**: the phone becomes a controller
of the usual layout (A B X Y, two bumpers, two triggers, two sticks, a D-pad, View, Menu and Home), for every game on
the box and for Home itself. Up to four phones at once, each a player of its own.

- **It's a controller to the box, not a page of buttons.** Each phone gets a controller of its own on the box
  (`boxpad.py`): a HID device through the kernel's uhid, the way a Bluetooth controller arrives. The box handles it
  exactly as it handles a wired controller:
  - on Home and in Sofa, its buttons are the remote's keys;
  - a native game gets its own controls (`games.json`);
  - the box's own games read each phone straight as a player of its own, with A B X Y named as on the phone.

  The TV says "Phone controller 1 connected", and the Games page lists it. (A box whose /dev/uhid isn't open falls
  back to uinput. There, the browser's games see only the last phone, as the browser takes every uinput device for
  one. The installer now opens uhid to the box's user, as it does uinput.)
- **On the phone:** it takes the whole screen, and works held sideways or upright.
  - **Left side:** a stick that starts wherever the thumb lands, or a D-pad (✚ switches, and it's remembered).
  - **Right side:** a drag area for looking round, and A B X Y. A thumb rolled from one button to the next presses
    that one.
  - **Along the top:** LT LB, View, Home, Menu, RB RT. LS and RS sit in the stick areas' corners.
  - **The rest:** P1 to P4 says which player the phone is, and ✕ goes back to the remote. On Android the phone goes
    full screen, turns sideways and keeps its screen on.
- **Quick.** One WebSocket per phone (`/api/pad`). A button goes the moment it's touched, the sticks once a frame
  at most. On this computer's loopback a touch reached the box in 16 to 18 ms (median of 50). Wi-Fi adds its own
  time, not measured yet.
- **Nothing stays held.** A phone that goes quiet for a second lets go of everything on the box: the Wi-Fi dropped,
  the phone locked, the page went to the background. That is long before Home held 4 s would start the TV's screen
  again. A phone back within a minute gets its controller back with its number, so the game keeps its player. While
  something is held the phone says so four times a second; idle, every 15 s.
- **From the TV's QR code** the remote comes through the relay, and a controller can't go that way. There the tab
  has one button, **Open the controller**, which opens it on the box itself over the home Wi-Fi, signed in by the
  phone's own link.
- **Who can use it:** a paired phone, on the home network, from the remote's own page. The socket checks all three.
- **Checked:**
  - In headless Chrome held sideways and driven by touch (`tests/test_box_phone_pad.py`).
  - On a Debian 13 stand-in, the box's system, with real uhid and uinput devices:
    - the box's Chromium (156) reads each phone as a standard gamepad, with every button where the games expect it;
    - two phones were players 1 and 2 in Gloamwell and in Neon Brawler, each with its own stick and buttons;
    - the box's controller daemon takes a phone and turns A, the D-pad, B and the stick into OK, the arrows and Back.
- **Not tried yet:**
  - a real phone over Wi-Fi, iPhone Safari, Android Chrome, or a Pi;
  - the secure (https) remote at home carrying the controller;
  - a phone set to open only https pages, which may refuse the relay's button (it opens an http address);
  - the first three seconds: the controller daemon looks for new controllers every 3 s, so on Home a phone's first
    presses can go unheard; in a game they count at once.

## 1.1.107

- **Edge Music's new mark on Home.** Edge Music changed its logo to a diamond split down its edge: a chevron and
  a play triangle. Its tile shows that mark in the Drawn, Phosphor and Pixel icons, and on the record's label in
  Glossy. Sticker keeps its cassette. "The apps' own" shows Edge Music's new icon by itself, from its site.

## 1.1.106

- **A report names the file a page couldn't load.** Report PCZ2UC said Sofa's page had two files not found (404)
  and not which ones, so nothing could be done about them. A failed load now carries its address, and a report
  keeps the name of a Sofa or box route (`/api/pair/…`, `/box/api/info`) where it kept only the first folder
  (`/api/…`). Titles, ids and keys after it stay out, as before.

## 1.1.105

From report PCZ2UC (a Pi 3 B+ on 1.1.104, the night of 2026-11-22):

- **Pairing the phone during the setup no longer fails.** Two saves of the paired phones at the same moment (the phone
  asking twice) took each other's half-written file, and the box's agent stopped that request with an error. Each save
  now writes its own.
- **Where's your Sofa lists only Sofas that are there.** The chooser kept every Sofa it had found since the box started,
  even ones that had stopped answering (a test server switched off, a computer gone to sleep). One that doesn't answer
  two looks in a row now leaves the list; the one you chose never does.
- The report also showed the Pi short of power since it started ("under-voltage"), which slows it and can make it
  restart by itself: the Pi 3's own 5.1 V 2.5 A supply, into the wall, fixes that.
- Tried with the box's agent on a Mac (`tests/test_box_report_fixes.py`); not on a Pi yet.

## 1.1.104

- **A terminal on the box.** Settings → This box → **Open the terminal**: a small window over the page with a shell on
  the box, as at a Linux computer's own keyboard. Type a command and Enter; up and down go through what was typed; Ctrl-C
  (a button too, for a remote) stops what's running; what sudo asks for isn't shown as it's typed; Back or Close
  closes it. A keyboard types in it, or the phone remote's Keyboard tab. It runs as the box's own user.
- Only Home's own page reaches it (the box's address, with the box's own header): not a phone, not a site in the
  box's browser, not a server's pages. The shell ends when the window is closed, or after an hour of nothing.
- Tried with the box's agent on a Mac (`tests/test_box_terminal.py`); not on a Pi yet.

## 1.1.103

**Edge Music is the box's own app now**, not the website in a tab. It opens at once, moves under the remote like
Home does, and is drawn for a Pi: flat, nothing moving by itself, covers at the size they're shown.

- **What's in it:** Home (albums, stations, artists, songs; and once signed in, the songs you like and what you played
  lately), Songs, Albums, Artists, Stations, Search and your account. An album, artist, station or playlist has Play
  and Shuffle and its songs.
- **The remote:** the arrows move the ring, OK plays, Back goes one step (the player, then the page before, and from
  the app's Home to the box's Home, the music going on). Play/Pause, Next and Previous work from anywhere, and so does the box's own "what's
  playing". In the player, left and right on the song's line move through it ten seconds at a time.
- **Search** with the remote (letters on the screen) or by typing on a keyboard or the phone. It looks through the
  songs the box already has: nothing typed is sent anywhere.
- **Sign in with a code.** Account → Get a code, then type it at music.edgeventure.uk/devices.php on a phone (or
  point the phone at the square). The box never sees a password. Signed in, a song liked on the box is liked
  everywhere. Listening needs no account.
- **Same music, same accounts** as the website and the phone app: the box's agent asks Edge Music's app API
  (`boxmusic.py`) and keeps the account's key to itself, in `~/.config/sofa-box/edge-music.json`; the page only plays
  the song and shows covers. The catalogue is kept on the card, so the app opens while Edge Music is away.
- **A box that has Edge Music already** gets the app in its place by itself (`MOVED_APPS`); a site added by hand
  stays as it is. The website is still there in the Browser.
- Not yet in the app: Spaces and messages, music videos, playlists' editing, songs from the wider network. A link
  lasts 30 days, then the box asks for a new code.

## 1.1.102

- **Save this disc from the player.** While a DVD or music CD from Home's disc tile plays, Menu has **Save this
  disc**: one press, and Sofa on this box saves it (a DVD's film under the name found for it, a CD's tracks as the
  disc names them) while it goes on playing. A message on the picture says what it's saving, or why it can't.
- Not on a Pi yet: tried with the box's player code against stand-ins (`tests/test_box_disc.py`).

## 1.1.100

**Save this disc.** A DVD or CD in the box's USB disc drive, kept in Sofa on this box.

- **On Home**, beside the disc's own tile (which plays it), **Save this disc**. It shows what's on the disc and asks
  where it goes: a DVD as a movie, or its titles as a show's episodes from the season and episode you give; a music
  CD as an album, each track a FLAC file with every bit of the disc's sound; a data disc's videos and music into the
  Inbox. Names are typed with the on-screen keyboard or the phone remote. Then it's in **Sofa on this box**: Movies,
  Shows or Music, like any other file there.
- **How it's going** on the same page, with Stop. You can go Home meanwhile, and the drive is opened shared so the
  disc can still be played (made that way; not tried with the player running).
- **Copy-protected discs are not saved.** A commercial DVD or a Blu-ray is said to be copy-protected and has no
  Save. Nothing on the card undoes copy protection, and the box fetches nothing that does.
- It's Sofa's own work (Sofa 1.5.29: `sofa/disc.py` reads the disc; ffmpeg, already on the card, packs it). The
  box's agent passes Home's questions to the box's own Sofa (`/box/api/disc`); opening the page starts that Sofa if
  it wasn't running (a POST: a plain look at the address starts nothing).
  Saving to a Sofa Server on another computer is done at that computer, with the drive plugged in there.
- The box's user joins the `cdrom` group at install, so Sofa may read the drive.
- **Not on a Pi yet, and no real disc drive has been used:** the page was driven in a browser on a Mac against made
  disc images, with arrow keys and OK (`tests/test_box_disc.py`), and the box's Sofa read a made DVD from an emulated
  USB drive on Linux 6.12 in a virtual machine (not the box's own system).

## 1.1.99

**Halogen: street racing through an open city.** A new game on Home, and the engine's parts for any game on roads.

- **A district to drive freely**, at nightfall: Stack Hill and its steep streets in the north-west, avenues between
  towers in the middle, the old blocks, sheds and quays on a bay. 81 junctions, 17.7 km of road and a thousand
  buildings with their windows lit, street lamps throwing their light on the asphalt, the rest of the city painted
  on the sky. It's made a square of 80 m at a time ahead of the car and given back behind it, as WYRD's country is.
- **Six races marked on the streets**, each a pillar of light to stop in: three sprints (Glass Mile, Hill Drop, Quay
  Run) and three circuits (Ring Zero, Heap Loop, Core Loop), against three to five rivals, through gates of light.
  A place in the first three in three races wins a third car; three wins, the fourth. Or pick a race from the menu.
- **Four cars, each its own**: KERNEL (rear-driven, even), PACKET (light, pulled by its front wheels), SEGFAULT (all
  engine: the fastest, and the one that steps out) and MUTEX (all four wheels driven). Eight paints. They are driven
  by a model of two axles and their tyres' grip, gears, weight that shifts, a handbrake and nitro; a slide can be
  held, and the front wheels turn into it a little by themselves. RT (as far as it's pulled) or A is the gas, LT or
  B the brake and reverse, X the handbrake, Y or RB the nitro, LB looks behind, the D-pad's up changes the camera,
  Select sets the car back on the road. The keys too (arrows or WASD, Space, Shift), and a touch screen's controls
  with tilt to steer.
- **A little map** of the streets round the car, the way it's heading up; speed in km/h or mph, the gear and the
  revs, the nitro; all drawn in the game's own picture.
- **On every box**: a Pi 3's rung draws three squares of city each way with plain buildings (7 to 14 thousand
  triangles, 17 to 30 draw calls a frame); from a Pi 4, four or five squares, every storey of windows, pavements and
  edge lines, a glow round the lights and a graded picture. With no real GPU the same streets are drawn the 2D way.
- **The engine** (Low3D) gains what it's built from, for the next game on roads and for the maker: `Roads` (a
  network of lines through junctions, the land cut level to them, their surface laid a square at a time, the nearest
  road and the way between two junctions) with `Roads.net`, `Kit.strip` (a ribbon laid on the ground), `Path.pace`
  (how fast a line can be taken), `Car` (how a car moves), `Kit.tower`, `Kit.lamp` and `Kit.car`, and a `Trail` that
  keeps each point's height. Nothing that was there is changed.
- Everything in it is made in code here: every model, surface and sound. Its names are its own invention (the
  title was looked up for a game of the same name and none found; the cars', races' and places' names were not).
- Measured as a stand-in Pi 3 (a Mac, the game's work made twenty times as long, one run): 60 frames a second in a
  race of six cars and flat out down the avenue, none of 600 late in either. As a stand-in Pi 4, the fuller look: one
  or two of 599 late. **No Raspberry Pi and no controller in a hand has run it yet**: how the cars feel is tuned by numbers
  and by the game's own driver, not by play.

**Also in this card: the player's Menu names sound and subtitle tracks by language.** "Spanish (Latin America)" where
a track used to be a number, and the box keeps the sound language chosen there for the next file it plays as it is
(with Sofa 1.5.25). Tested without mpv (`tests/test_box_languages.py`); not yet run on a box.

## 1.1.98

**The 3D camera turns two ways, and both have weight.**

- **What was wrong.** WYRD's view turned at full speed from the first frame and stopped dead when the stick or key was
  let go; a sideways push with a little up in it lowered the eye as it turned (half the way from the middle eye to the
  high one in a second); the view never came round by itself, so with the lower eyes you walked out of the side of
  the picture or towards yourself; a mouse did nothing but the wheel, which jumped the height; and nothing brought the
  eye in when ground stood between it and the delver.
- **The engine's camera has two ways round** (Low3D's `Follow`, its `mode`). **Action**: the eye sits behind you. Turn
  it and it stays a moment, then eases round behind the way you walk; hold a button and it's free look. **Orbit**: the
  eye circles you and stays where you leave it; it never moves by itself. In both, turning runs up to speed and back
  down, small pushes turn finely, a stick's play does nothing, and it's the same turn at 30 frames a second as at 60.
  A mouse dragged with a button held looks round, the wheel brings the eye nearer or farther, and rising ground or a
  wall between pulls the eye in. The way it was is still there (`"fixed"`) and is what a game gets unless it asks.
- **WYRD** starts with Action and has both in Options (**Camera turns**: Behind you as you walk, or Only when you
  turn it). The right stick turns and tilts as before; RT held is free look (RB still drinks); Z and C turn, V steps
  the height; on a touch screen the right thumb's drag turns it. With Orbit, the arrow keys turn and tilt the view and
  W A S D walk. The wheel now zooms (it stepped the height). In the 2D look the eye is where it always was.
- **Tidewing and Ironmaw are as they were**: a skimmer wants the chase camera it has, and Ironmaw is first person
  with its own curve and mouse look.
- **The maker's setup** has both in its camera question (follow, action; follow, orbit; follow, plain), says what a
  game writes for each, and starts a 3D action-RPG and an open world on action.
- **Not yet** tried with a real controller or on a real Pi. Houses and trees don't pull WYRD's eye in: they are cut
  away near the eye as before.

## 1.1.97

**The Games page: every game a real card.** The owner's word for it was "meh".

- **New pictures of all fourteen games, taken from the games themselves.** Three of the old ones were title screens,
  WYRD's was a floor of the Maw from before it had a country, and most had the game's own writing all over them. A
  new tool, `tools/game-art.mjs`, opens each game, brings it to a moment worth showing (`tools/game-art.json`: playing
  itself, or stood somewhere with its writing put away) and photographs it: the picture behind the page (1280 x 720),
  a row's small copy (640 x 360) and, new, **a square face** for a small tile (256 x 256). WYRD is Hearthrim's square
  at dusk. Nothing in a picture comes from outside the game.
- **A card says what the game is.** Under its name: its kind, 2D or 3D, who plays. On the game the remote rests on:
  its kind, 2D or 3D, players, and what it's played with (controller, keyboard, touch, and the TV's remote for the
  three games that need no more than arrows and OK). These are in `games.json` now (`kind`, `shelf`, `dim`, `with`,
  `line`) and the tests hold each against the game's own page: 3D is the engine it loads, the remote is its layout.
- **Where you left it.** Continue's cards say where each game stands, from the game's own save: "Wren, level 12",
  "5 of 12 courses open", "4 of 12 heists pulled", "Stage 3 of 5". OK on a game you've played says **Continue** and
  where, with a bar where the game has an end to count towards. The saves are read by one new file,
  `games/shelf.js`, never written; only for Continue's few and the game in focus, never the whole list.
- **Rows by kind**: Continue, then Adventures, Action, Racing, Puzzles and tactics, Quick ones, Play together; then
  the games from Debian, more to get, controllers, as before. On a box where nothing has been played yet, the first
  row is WYRD and the newest. (New on the box and The box's own, which listed everything twice, are gone.)
- **Three looks, one markup**, on the page's last row: **Marquee** (wide pictures: the default), **Shelf** (covers,
  the name on the picture, more to a row) and **Index** (a list in a fixed-width face). The choice is kept on the box.
- **Home's row of games starts with the ones worth seeing**: what you played last, then WYRD, then the newest (it
  opened on the three smallest games). Its tiles use the small pictures (they were the full 1280 x 720, a tile's
  size four times over), and say Continue and where. On Classic, a game's tile shows its face, not an emoji.
- A Pi 3's rules are as they were: a press draws the ring and nothing else, the picture behind changes once the
  remote rests, and stands still.

## 1.1.96

**Trees that are grown, and the maker's kit screen.**

- **The engine grows trees.** Low3D's kit has a new part, `Kit.tree`: a trunk that leans and narrows out of its
  roots, boughs off it, and a crown made of clumps (or a fir's skirts, or flat caps on crooked boughs, or bare
  boughs), each darker underneath and lighter on top. One seed, one tree. Three details: the plainest is a few dozen
  triangles, the fullest a few hundred. Five trees to start from: a fir, a birch, an oak, a crooked tree and a dead one.
- **WYRD's six trees are grown** on the fuller look (a Pi 4 and up, and a computer): the firs of Hearthrim, the
  birches of the Briarholt, the Fenmoor's fruit trees, the crooked trees of Cragfell, the great grey trees of the
  Cinderreach and the Greywyrd's lit ones. Each was a trunk and one lathed shape; now each has five grown forms. On a
  Pi 3's rungs and in the 2D look they are the shapes they were, vertex for vertex.
- **The maker has a kit screen** beside setup and poses: every thing the engine's kit builds, one at a time, on a
  ground a metre to a line, under day, evening, overcast or night, at each detail and from any seed. It says what the
  thing costs (triangles, bytes on the GPU, how much of the floor's frame) and gives the line a game writes for it.
- **`tools/kit-sheet.mjs`** pictures the whole kit on one sheet, or two checkouts side by side.
- **Not yet** on a real Pi 4 or 5. The grown trees add triangles on the fuller look: on a computer's top rung,
  from a twentieth more in Hearthrim to half as many again in the Fenmoor's open country.

## 1.1.95

- **A daily show on Home.** Continue watching names a daily show's episode (the news, a recording without an episode
  number) by its day, "Fri, Nov 13 · Storm Watch", as Sofa 1.5.22 lists them, not "S2026 E1113". With an older Sofa
  nothing changes.

## 1.1.94

**The maker asks first, and saves.** The maker (`games/maker/`, for a computer; not on Home) gets a setup screen
beside its poses. It asks:

- what kind of game it is (thirteen kinds, from a 3D action-RPG like WYRD to a puzzle like Cosmic Cascade)
- how it looks, who plays it and with what
- the weakest box it must run on and the strongest it should use, and the frame rate
- where it ships, how the camera works, and in which languages

It says what it makes of the answers: the runtime, the page the game starts from, and the rungs from the floor to
the ceiling, each with its budget where one has been measured (so far only a Pi 3's). The answers go into the game as
two blocks of its own, its profile and its camera. A new game starts from one of two starting pages, Low3D's or
Low2D's, each an empty scene with a block you move and those blocks already in it.

The maker now opens games from a games folder on this computer (Chrome and Edge), or from a single page file, as well
as from the box's list. Saving writes only the blocks that changed (poses, profile, camera) back into the game's page.
Every other byte stays as it was, and a page changed on the computer since it was opened is never written over. A page
file comes back as a download. The pose screen's meters now measure against the budget of the game's own floor.

On a box the maker only shows and tests games: nothing it serves can save a file.

## 1.1.93

The box's page games on a phone or a tablet: each one notices by itself and is played by touch, with tilt if you
want it.

- **A game opened on a phone or a tablet plays by touch.** Its own controls are drawn on its picture: a stick where
  the left thumb lands, the game's buttons by the right thumb, each with what it does in that game (JUMP, STRIKE,
  DASH…), the first one big in the corner, and a pause button at the top. The game hears them as one more
  controller under the names it already reads, so nothing in its rules changed. A thumb rolled from one button to
  the next presses that one; two thumbs work at once. A controller picked up or a key pressed hides them; the next
  touch brings them back. It's pad.js's (`SofaPad.touch`); see ENGINE.md, "Touch".
- **Every game on the list has its own layout**, as a few lines of data in its page: Tidewing and Micro Drifters to
  race (GO or GAS, CARVE or BRAKE, BOOST or DRIFT, …), Ironmaw and Void Drifter with the right thumb to aim, WYRD with
  a stick, a drag of the right thumb to turn the view, and ACT (strike, or use what's in reach), ROLL, SKILL, SKILL 2,
  DRINK, FIRE and RIDE, its BAG at the top (and Salvage and Let go of one beside ◀ Back on those screens), Cinder
  Knight, Neon Brawler, Shadow Heist and Gloamwell with a stick and four to seven buttons (Gloamwell's GEAR at the
  top), a D-pad for Cosmic Cascade and Neon Dodge (Rune Tactics' tiles are tapped instead), Sky Hop a stick and GO.
  Pair Up's cards are tapped, and now fit four across a phone held upright.
- **Where it helps, the game's own touches:** in Rune Tactics tap a tile to put the cursor on it, again to choose it
  (and the actions and the map's places the same way); in Cosmic Cascade tap a column to send the gem there, again to
  slam it, swipe to move it, down to slam, up to hold, and tap a puzzle to pick it; in Neon Dodge tap or swipe to
  either side to change lane.
- **Menus are tapped.** Tidewing's and Ironmaw's items, with a ◀ Back at the top left of a screen that has a way
  back; the 2D games' menus with rows a finger can hit, ◀ BACK, and a tap outside going back; an option's value goes
  back one on its left half and on on its right. Gloamwell's title, saves, classes, pause and options rows are tapped
  too, with no buttons over them; its other screens work with the stick, OK, BACK and the pages.
- **Tilt as a stick, if you want it**: off until turned on in the game's options (TILT; "Tilt to steer" in
  Tidewing), or the line under Neon Dodge's and Sky Hop's titles. An iPhone or iPad asks first, as it's tapped. The
  racers and Sky Hop steer with it; the rest move with it. Kept for each game. A thumb on the stick wins.
- **Rumble becomes a buzz** on a phone that has one (not an iPhone: Safari has no vibration).
- **Phones held either way.** A 16:9 picture on a phone held upright has a line under it: turn the phone on its side.
  The controls keep clear of a notch and the home bar. The first tap asks for the full screen where the browser gives
  it. **Add to the home screen** gives each game its own icon and name and opens it full screen on its side (each
  game's `app.webmanifest`, with icons drawn in the games' own letters by `tools/game-apps.py` from `games.json`).
- **On the box nothing changes**: no touch screen means nothing shown, drawn, joined or stored, and still nothing laid
  over a game's picture. pad.js's own frame takes the same 30 ns or so as before, and on the games bench (a Mac standing
  in for a Pi 3, before and after taken in turn) every game holds what it held, with the same draw calls.
- The same pages are the arcade's on edgeventure.uk (updated there after this is merged).
- **Not yet** tried on a real phone or tablet: in Chrome's phone and tablet emulation, with touches made by hand.

## 1.1.92

**A tuner at home, on the box.** Live TV's Antenna and Recordings were already on the box (they are Sofa's own pages);
the box's own player now knows the guide and records. Needs Sofa 1.5.20 or later on the Sofa computer; with an older
Sofa the player is as it was.

- **The guide in the player.** A tuner's channel by its own number (5.1), and on its banner what's on, its episode, and
  what's next and when, from the household's guide. Up and down go through the tuners' channels in their own order,
  and the banner follows. The guide comes after the channel changes, never before it: changing channel is as quick as
  it was.
- **REC in the player.** On a channel at home, REC (a remote's record button, over HDMI-CEC too), R on a keyboard, or
  Menu → Record opens the Record sheet: **this programme** (to the end the guide gives, an hour without one), **the whole
  series** (every showing from now on, new ones only for a new episode), or, while one is set, **stop recording** and
  **stop the series**. The sheet is drawn by the player itself as the key is pressed; OK asks Sofa, and the screen
  says how it went or why not ("Every tuner was in use…"). While a channel records, the panel says REC and until when.
  A controller's Start opens Menu, so a controller records too.
- **Recordings play in the player**, from Live TV → Recordings: from where they were left, with Skip intro when Sofa
  found one, as any episode or film does.
- Not for everyone: the page says which channels may be recorded (a tuner's, or a list on the home network), and
  never for a Visitor, a Kids profile or a guest. Sofa refuses anyone else anyway. A channel that can't be recorded
  says why when REC is pressed.
- Tested against the stand-in tuner: the box's agent with Sofa itself, the box's pages through its agent by the keys
  only, and the Record sheet in mpv itself (Debian 13's mpv 0.40). Press times on a stand-in Pi 3 are in the pull
  request. **No real HDHomeRun, TV remote's REC button or Raspberry Pi has run it.**
## 1.1.91

**What a Raspberry Pi 3 B+ showed in an evening on 1.1.86** (report 5V995Z), dealt with. Tried on a stand-in for a Pi 3
(four cores and 1 GB, with the card's Chromium 156, cage 0.2.0, mpv 0.40 and WirePlumber 0.5) and in a browser on a
computer; not on a Pi yet.

- **Short of power, said once and plainly.** That Pi was short of power from its start and slowed itself down, and was
  at its soft temperature limit when the report was sent. Home's one note a start had gone to the heat it saw first,
  twelve minutes before the power: so it never said the power. Now each problem, power and heat, is told once, and the
  box keeps that across starts: a box left on a weak supply doesn't say it at every start. It counts as told once it has
  been on the TV for a few seconds (not drawn behind an app or with the box asleep), and after a start that goes six
  hours with power enough (an evening on a new supply), a problem that comes back is told again. The note says what the box saw ("Since it
  started the power reaching it has dropped too low and the Pi slowed itself down to keep going") and what fixes it: the
  Raspberry Pi's own 5.1 V power supply (2.5 A for a Pi 3, 3 A for a Pi 4, 5 A for a Pi 5) plugged into the wall; a phone
  charger or the TV's USB socket gives 5 V or less. Settings → Help and `sofa-box doctor` say the same. The box doesn't
  take itself down a notch while short of power: at rest on Home it uses about 2% of one core on the stand-in, nothing
  worth saving. What loads a Pi 3 is decoding video by its processor and waiting on Sofa converting, both below.
- **After an app, the same Home comes back.** That Pi's Home came back hidden after an app; its box put a new Home in its
  place and, 1.5 s later, started the whole browser again, because the new page hadn't loaded yet. The box froze Home
  behind every app, and a Home frozen just as it comes back in front stays hidden on the TV (made to happen on the
  stand-in, though not the way the Pi's own steps then failed to bring it back). Now Home is never frozen (on the
  stand-in: 3 times in 3 apps opened before, none now; behind an app it costs the browser no more processor time either
  way), the box knows which page is in front before it asks the browser to bring it there, a page brought in front just
  as it was put to sleep is woken again, a new Home gets up to 12 s to load before it's judged, and the pages of a browser
  that has gone are forgotten. What the box knew each time (what the page says of itself, whether the box had put it to
  sleep and behind what, what's in front, how many Homes) goes in the journal and the report, the line for a new Home
  says why it came to that, and if the page put in front for a moment is hidden too, the report says the browser's
  window isn't shown (one way the Pi's case could have gone, which the stand-in didn't give).
- **Presses that draw less.** The App Store's box above the rows (the app the remote is on) was made anew on every press,
  and the line about DRM made it taller for some apps: every row under it moved, and the page was drawn again. It's one
  size now and drawn in place: on the bench, pieces drawn again per press in the store 10.7 → 6.0. Each framed icon (the
  glossy look, and the other looks) was a layer of its own on the graphics chip, which a Pi 3 sorts and draws on every
  press: Home as that box has it, 19 layers → 8; the App Store, 41 → 27; the same picture (compared in three looks: a
  letter a pixel or two higher at most), and the opening card now shows a letter-only app's letter on its colour (it was white on white). OK on
  Home draws its opening card first and then asks the box to open the app (an OK on Home took up to 4.8 s on that Pi;
  the app starting to load in the same moment fits that).
- **H.264 plays as it is, on the Pi's video chip.** That Pi decoded the four videos of the evening that started by its
  processor, H.264 its chip decodes (on 1.1.73 the same Pi used the chip). The box asked mpv once, at its start, which decoders it has, and
  gave it 10 s to answer; on a start as busy as a Pi 3's that could run out, and "no answer" was kept as "no" until the
  next start. Now a Pi 3 asks for its decoder (v4l2m2m-copy) as soon as the board has it, and mpv is asked again until it
  answers. The report says what was asked for and, when the chip wasn't used, mpv's own words.
  - **Converted only when it must be.** Sofa took the box for a browser: a TS or an AVI file, DTS, TrueHD or PCM sound, or
    a standard-definition MPEG-2, XviD or VC-1 picture (not interlaced: Sofa takes a DVD's combing out) was converted,
    though the box's mpv plays them all. The box now
    tells Sofa so, and Sofa 1.5.16 sends them as they are (a TS, an AVI, a film with DTS sound: converted before, as it
    is now). Still converted: what a Pi 3 can't decode (HEVC, 10-bit H.264, more than 1080p).
  - **720p is learned from what says so.** Frames dropped at 1080p made the box ask Sofa for 720p from then on, so every
    1080p film was converted. They count now only when the video chip decoded them and the Pi had power enough; a 720p
    learned before is forgotten once. The report's settings line says what the box has learned.
  - The report's line for each video says how Sofa sent it and why ("converted by Sofa: 1080p picture (this device plays
    up to 720p)", "repackaged by Sofa: DTS sound"), with Sofa 1.5.16.
  - The 12 s that video took counts from mpv's start: Sofa starting to convert it, its first piece of four seconds,
    and mpv reading it. A film the box plays as it is starts without any of that.
- **HDMI sound without gaps.** The TV's sound ran dry ten times that evening ("snd_pcm_mmap_commit error: Broken pipe"),
  mostly as a video or a game started or ended. PipeWire's sound thread ran at an ordinary priority: it asks RTKit for a
  real-time one, and the card has no RTKit ("RTKit error: ServiceUnknown", as on the stand-in without it; with it, no
  error). RTKit is on the box now, and the Pi's HDMI output keeps periods of 1024 frames with 2048 more ahead (about
  43 ms, which mpv counts in to keep the picture in step), as WirePlumber already does for a virtual machine's sound. An
  update starts the box's sound again with them. (On the stand-in PipeWire was started by hand; on the card it's a
  user service that starts with the box, which the next report shows: no "RTKit error" lines.)

## 1.1.88

**Hearthrim looks like a place, and so does each region round it.** A pass over how WYRD and the engine draw: shadow,
the things people build, what lies on the ground, the air.

- **Shadows.** What stands throws one: houses, the well, the riftgates, lamps, and what's in a yard on every box;
  trees and rocks too on the fuller look (a Pi 4 and up). They're laid on the ground as each piece of the country is
  made, in the ground's own colour, darker: nothing see-through, nothing worked out again each frame.
- **Houses.** Hearthrim's eight are built anew: a stone foot, plastered walls with their timber frame, a door of
  planks with a stone step, shuttered windows that are lit, shingles in bands, gables with their boards, a chimney;
  three kinds (red tile, slate, brown). On the fuller look flower boxes under the windows and a lantern by the door.
  Each has a yard: logs piled against a wall, barrels, a crate, a bench. You walk round them, not through.
- **The square** is paved: rings of flagstones round the fount, no two the same grey, warmer under the lamps.
- **Light on the ground.** A pool of it under each lamp outside the square, and what a house's windows spill before
  its door.
- **A meadow, and wind in it** (the fuller look). Round Hearthrim the ground is grass now, clumps of it, as many as
  the box's rung can carry, with flowers and stones among them; the grass, the flowers and the trees' crowns move
  with the wind.
- **Smoke** rises from Hearthrim's chimneys and drifts off with the wind.
- **The picture is graded** on the fuller look: richer, its lights warmer and its shade cooler, darker towards the
  corners. And the open country's sun stands a little higher and stronger on every box, the shade under it cooler.
- **The five regions** have their own things now. Each camp has houses built its region's way: log cabins with moss
  on the roof in Briarholt, plank houses on stilts with thatch in Fenmoor, stone with slate in Cragfell, charred
  boards under rusted iron in the Cinderreach, pale stone in the Greywyrd; each with its yard, and a hut by each far
  well. The ground has its own: brambles with berries and toadstools, reeds with their heads and lily pads on the
  pools, scree and cairns, embers in the ash, crystals; and here and there a fallen log, a dead tree, a stump burnt
  black, standing stones, a spire of crystal, a cave's old stones. Patches of moss, leaf litter, gravel, mud or ash
  break up the ground, and the Cinderreach's lava lies in rounded pools along its crack. On the fuller look each
  region's grass is its own colour.
- **Each region has its own air**: the fog's colour and how far it carries (the fen is misty), and on the fuller look
  how the picture is graded, blended as you cross from one into the next.
- **Shadows of what moves** (the fuller look): the delver, the townsfolk, the foes, what you ride and your pet throw
  real shadows on the ground and on everything that stands still, along the sun, as the shadows laid on the ground do.
  Where one crosses a laid shadow, it's no darker. The spot under each is softer now.
- **The ground is shaded smooth**, on every box. It was big flat triangles, each lit as one face and tinted at random,
  so the country looked like broken tiles; now the light rolls over it and the colour runs from one place to the
  next. Cliffs keep their cut faces. Patches of moss, mud and ash fade into the ground at their edges, the light under
  a lamp falls off softly, and a window's light is brightest at the wall. Nothing more is drawn (the same corners, as
  many of them), and at a Pi 3's rung a piece of the country is built as fast as before (timed on a Mac standing in
  for one, not on a Pi).
- **What stands is darker at its foot** (the fuller look): a trunk, a rock or a wall where it meets the ground.
- **The camera moves** (the 3D look): from the old eye, high and looking down, to a low one with the sky, the horizon
  and the lit houses ahead, and round the delver: the right stick (up lower, down higher, left and right turn the
  view), or Z, C, V and the wheel on a keyboard; Options keeps the height a game starts at, high as before. Walking
  follows the turn, and the map shows which way the eye looks. Underground nothing past the dark is drawn, so the
  Maw costs a Pi 3's rung no more low than high. The 2D look keeps the old eye. Low3D: `Follow`, a camera above and
  behind one on foot that the player moves.
- **The delver moves through its poses** (the 3D look) instead of jumping between them: the walk through its four steps,
  the breath between its two, and each swing, cast and roll eased in from what showed. A delver in a mantle or with a
  relic keeps a pose at a time, as do the townsfolk and the foes. On a Pi 3's stand-in the same work a frame, and
  about 41 KB more sent. Low3D: `Rig.bind` (a body built once and moved), `Rig.mix` (a pose between two), `Skin`.
- **The delver and the townsfolk** have more to them: a buckle and a pouch, a collar, a fringe of hair, boots turned
  down at the top; the delver carries a pack with a bedroll, the smith wears an apron, the herbalist a satchel, the
  weaver a shawl.
- **Low3D** (the engine, for every game): `Kit.house`, `Kit.barrel`, `crate`, `woodpile` and `bench`; `Kit.lay` (a flat
  shape laid on the ground and lit with it) and `Kit.cast` (the shadow a thing throws, laid the same way); `Land.on`
  (the ground's height as it's drawn, where `at` is smooth between the corners); `GL.wind` with `Mesh.sway` and
  `Mesh.facing`; `GL.grade`; `GL.shadows`, `caster` and `shadowsDone` (the shadows of what moves), `M4.ortho`;
  `Kit.house` walls of logs, stone or planks, and on stilts. A cast shadow is marked in its vertices (`Mesh.LAID`), so a renderer that throws the
  shadows of what moves can leave ground that's already in shadow as it is. `Land.part(…, {soft})` shades a land's
  ground smooth (`Land.soft`), `Land.norm` is its normal anywhere, and `Kit.lay` and `Kit.cast` take it (`norm`) to
  light what's laid as the ground under it is.

## 1.1.87

**WYRD: Hearthrim's well and its riftgate stand in the open.** In 1.1.86 both stood close behind a house of the
square, and the eye looks from the south: the well couldn't be seen at all, the gate only by its tips, and a delver
who came back to the game, or woke after a fall, woke behind that house's roof.

- **The well and the riftgate** are six metres further into the square (the well by the stash, the gate by the Loom),
  with nothing between them and the eye. A delver wakes beside the well, and one who steps out of the gate stands in
  front of it, both in plain sight. Nothing else in Hearthrim moved.
- **Behind a house** a delver is drawn through it in the box's green, as they already were behind a tree's crown. The
  eight houses of the square are tall enough to lose a delver behind; now none does.
- Saves are as they were: a delver's well is kept by its number, not by where it stands.

## 1.1.86

**WYRD is a skilling game in an open world now.** The descent down the Maw is all still there; round it there is a
country to work in, five skills to learn, and something given at the top of each.

- **The Rimlands.** Hearthrim stands in the middle of a country 780 m across, and five wilder regions lie round it,
  each with its own ground, tree, ore and creatures: the Briarholt, the Fenmoor, Cragfell, the Cinderreach and the
  Greywyrd, harder the further round. A road runs from Hearthrim's square to each region's camp. The box holds only
  what's near: the land is made a 30 m piece at a time as you come to it and let go behind you.
- **Wells, as in Gloamwell.** Eleven of them across the country, each with a name. Drink and you're mended, and it's
  where you wake if you fall. A rope goes down under every well into a cave three depths deep, any depth you've reached
  before open to you again: its region's ore thick in the walls, the next kind mixed in from the second depth, and a
  great vein of it at the bottom. A cave is dark; a torch (Firemaking 15) and a Glowbat each show more of it.
- **Riftgates.** One in Hearthrim and one in every region's camp. Touch a gate and it knows you; from any gate you can
  step to any other you've touched.
- **The Thornhollow.** A barrow in the Fenmoor: two halls with silver and cobalt in the rock and rowan and blackthorn
  roots to fell, an inner door whose braziers want Firemaking 30, and the Thorn King's hall behind it. The first time
  he falls he leaves a weapon with a name; every time, the best pieces in that country.
- **Five skills, each to level 75.** Mining and Woodcutting gather, a swing at a time for as long as you stand there:
  six kinds of ore and of tree, opening at levels 1, 12, 24, 38, 52 and 65. Smithing turns ore into bars at a furnace
  and bars into gear, a better pick and hatchet (each one quicker) and saddles at the anvil. Firemaking turns logs into
  fires where you stand: a fire mends you, leaves the embers a furnace needs for silver and better, and does more as
  you learn. Summoning grows with the creatures bound to you at a kinstone: five pets that show themselves while you're
  at their trade, and three mounts that answer a saddle. One pet walks with you and helps (it lights the dark, carries
  twenty more, brings a second ore or log, makes every swing quicker, or teaches a tenth more); a mount is ridden, up to
  nearly twice as fast.
- **How long it takes.** One curve for all five, just under 300,000 xp to 75. Mining and Woodcutting are about three
  hours each at a steady pace (a pilot felling in the real country, walking tree to tree with the hatchet its level
  allows, took 2 h 52 min of the game's time), Smithing about an hour and a half on the ore mined on the way,
  Firemaking about an hour on the logs, and Summoning comes with the rest.
- **Level 75 is a moment.** The screen flashes the skill's colour, paper flies up from the foot of the picture and
  falls from the top, three lines stack up in letters you can read from the sofa, a fanfare plays, lights go off round
  you and you cheer.
- **Mastery is given, never bought.** At 75 a mantle and a weapon are in your bag by themselves: Veinwarden's Mantle
  and Lodebreaker (Mining), the Anvilborn Mantle and Forgeheart (Smithing), the Heartwood Mantle and Thornsong
  (Woodcutting), the Emberwake Mantle and Cindercrown (Firemaking), Kinbinder's Mantle and Wyrdfang (Summoning). Each
  mantle has a perk for its skill while it's worn. The weapon keeps two points of damage under the best weapon that has
  ever dropped for you (or come off the anvil), with three powers of its own, and grows the moment a better one does.
  Both are worn on the delver as they are: the mantle sways, light runs down its lines, and the weapon is lit along its
  edge. Neither can be salvaged.
- **On the screen.** What you gathered and the xp for it rise from where you got them; the skill you're learning shows
  its level and how far through it you are; the pack says how full it is (40, more with a carrier); the little map
  points home, to the nearest well and to the nearest gate. **Skills** and **Your creatures** are in the pause menu. A
  controller: LB lights or feeds a fire, LT calls your mount; from a remote, both are in the pause menu.
- **A fuller look where the box has room.** On the engine's upper rungs (a Pi 4 and up, a computer) the country grows
  thicker and is seen further, and from 720 lines up what's lit spreads as light over the picture: lamps, fires, the
  cracks of the Cinderreach, the mastery gear. A Pi 3 gets none of it and pays nothing for it. **Glow** in Options
  turns it off.

**In the engine (Low3D).** `Stream` (a world's still things in chunks that come and go with the eye, each one mesh, its
making spread over frames), `Mesh.stamp` (a thing built once and set down many times: the engine's instancing),
`Land.part`, `Confetti` and `Banners` (both in the game's own writing, one call), and `GL.bloom`. All in
`games/ENGINE.md`. The game's rules (the curve, what a level opens, the creatures, the mastery weapon) are a script of
their own in its page, and the box's checks play them without a browser.
- WYRD: every skill has an emblem of its own (a pick and its stone, an anvil and its spark, a pine with the cut in
  it, a flame, a clawed print). It is on the back of that skill's mastery mantle, beside the skill on the HUD and
  each level gained, on the level-75 banner, on the Skills screen and in the bag.
- Where lights are given a glow (strong hardware), only lights glow now: bare skin in the sun did too.

## 1.1.85

**Sofa Box OS for a PC on a DVD**, and **Sofa Box Imager 0.3.0** burns it.

- **A live DVD beside every PC image**: `sofa-box-pc-dvd.iso` on the newest card's release, and
  `sofa-box-os-X.Y.Z-pc-dvd.iso` on each version's own. It's the same system as the USB stick, file for file (the
  image's root as it is, in a squashfs), started by Debian's live-boot, which puts it together in memory over the
  disc. A PC starts it from its DVD drive, newer PCs and older ones, **with Secure Boot on or off** (the
  Microsoft-signed shim and Debian's signed GRUB for a disc, as the stick has). It runs from the disc and keeps
  what's set up until the PC restarts.
- **Install on this computer works from the DVD too** (Settings → This box): it says it runs from the DVD and
  forgets what's set up when the PC restarts, and installing keeps all of it, on the PC's own drive. The DVD drive
  is never offered as a drive to install on, nor a stick the disc's file was written to.
- **Proven on GitHub before it's published**: the DVD started as a disc in QEMU with Secure Boot on and on an older
  PC (Home, Sofa, the TV's screen and the phone remote each checked, and that it runs from the disc), then installed
  from onto a blank drive, which starts the PC by itself. Not tried on a real PC or a real disc yet.
- **Sofa Box Imager 0.3.0: On a DVD.** A third choice beside For a Raspberry Pi and For a PC. It lists the Mac's DVD
  burners with the disc in each, offers only one with a blank DVD big enough, downloads the disc's file, checks it
  against the list, and burns it with macOS's own `hdiutil burn`, which reads the disc back to check it and ejects
  it. No password: nothing is erased (it never erases a disc). It has never burned a real DVD: there's no burner here.
- The list for the Imager carries the DVDs under a tag of their own, which Raspberry Pi Imager never offers (it
  writes, it doesn't burn: the stick's image is the one for a stick).
- The PC image's EFI partition is mounted "nofail": a box starts without it, as the DVD does, and if it's ever
  damaged.

## 1.1.84

**Install on this computer.** A PC started from the Sofa Box OS USB stick puts it on one of its own drives, and starts
from that drive after, without the stick.

- **Settings → This box → Install on this computer**, shown only on a PC running from a USB stick. It lists the PC's
  own drives, biggest first, each with what's on it now (by label: "SYSTEM, Windows, Recovery"), and the ones it can't
  go on with why (read-only, in use, too small). Never the stick itself, a disc drive or the box's own compressed
  memory.
- **The drive is said twice by name** before anything happens ("Erase WD Blue SN580 (512 GB)?", then "Sure? Nothing on
  it can be got back after this.", which starts on No), and the box goes ahead only for that drive exactly as it was
  listed (its path, serial and size). The installer checks it all again: a whole drive, not the stick, nothing on it
  in use, big enough.
- **Everything on the stick goes with it**: settings, apps, sign-ins, Wi-Fi, files. It takes a few minutes; the TV
  works as usual meanwhile and shows how far it's got. Then: take the stick out and restart the PC. The stick still
  starts on its own afterwards, and Settings on it says which drive it went on.
- **It starts like the stick does**: by UEFI with Secure Boot's signed chain (shim, Debian's GRUB and kernel) or by
  BIOS, and it's added to the PC's own start list where the PC takes one (`efibootmgr` is on the PC image now).
- By hand: `sudo sofa-box install-to-disk /dev/nvme0n1 --yes`.
- Files no longer shows the stick's own boot partition as a drive, and leaves the drive being installed on alone.

**Proven on GitHub** before every PC image is published: the image started as a USB stick beside a blank 16 GB drive,
installed through the box's own `/box/api/install` as the TV does it, then the PC started from that drive alone with
Secure Boot on and with BIOS, each with the usual checks (Home, Sofa, the TV's screen, the phone remote) and that the
root is the drive's and fills it. Not tried on a real PC yet.

## 1.1.83

- **The maker's first page: poses.** A page for a computer with a mouse, at `games/maker/` (not on Home): it reads a
  game's own page, draws its bodies as the game bakes them, and turns their poses joint by joint. Mirror a pose, put it
  back as it was, play a clip at the rate you pick, see every body in a line-up, look at it as a Pi 3 draws it (360
  lines), and watch the draw calls and triangles against a Pi 3's frame. What you change is copied out as the game
  writes it, one pose or the whole block; nothing is written back into the page yet. It's the first part of our own
  game maker on Low3D and Low2D.
- **Bodies in the engine (`Rig`).** Low3D now has the skeleton WYRD's bodies were built on: 15 joints, poses as
  numbers (swing, roll and turn for each joint), the other side's pose (`mirror`), clips by name, and things held or
  worn placed in a joint's frame. A game's look stays its own; the maths is the engine's. WYRD moves onto it unchanged:
  its 25 poses for 21 looks, at two sizes, bake to the same bytes as before (1,050 meshes compared).
- **What a game marks for the maker.** WYRD marks its packed models, its poses and its bodies in its page
  (`/* maker: poses */` … `/* maker: end */`), each block using only the engine and the blocks before it, so the maker
  reads them straight from the game. Hearthrim's six townsfolk got a table of their own looks for it. How it works is in
  `games/ENGINE.md` ("Bodies, a pose at a time" and "The maker").
- **Measured** with `tools/games-bench.mjs` standing in for a Pi 3 (on a Mac, not a Pi), WYRD playing itself before
  and after: 60 frames a second with none late, both times.

## 1.1.82

- **WYRD, a new game of the box's own.** An action-RPG down the Maw, in 3D on Low3D. Hearthrim sits on the lip of the
  Maw; below it lie six strata, two wild floors and a lair each, and a power in every lair: the Warden, the Drowned
  Wyrm, the Bone Tyrant, the Devourer, the Rust Colossus and the Sovereign of Ash. Past the Sovereign the Endless
  Descent goes on as far as you can. The weapon you hold gives you your moves (a blade, an axe, a bow or a staff, two
  skills each), a roll gets you out of the way of what the powers mark on the ground first, and draughts heal. Pieces
  come in five kinds of rare, with powers and names of their own; ore and herbs from the floors become gear at the
  smith's and draughts at the herbalist's, and the Loom reweaves a piece's powers. Three delvers are kept on the box.
  A controller first, or the keyboard; `#demo` plays a floor by itself for the games check.
- **How it's drawn.** Its floors are land with height, built as they're reached, their light baked in; its people and
  the risen dead are bodies built in code, each pose baked into one mesh (one draw call a body); its props, weapons and
  creatures are WYRD's own models. Measured with `tools/games-bench.mjs` standing in for a Pi 3 (on a Mac, not a Pi):
  60 frames a second with none late in 600, 26 draw calls and 11k triangles a frame, the game's own work 6 ms a frame at
  the median (made 20 times as long), nothing laid over the picture. It hasn't been tried on a real Pi yet.
- **`tools/low3d-models.py`** turns models made elsewhere (glTF, in flat colours) into data for a Low3D page, with fewer
  triangles where asked, with Python alone: no Blender. See ENGINE.md, "Models made elsewhere".

## 1.1.81

What the owner found trying 1.1.73 on a Pi 3 B+ (report KWMMM3): "It seems stable, it works, setup is smoother than
ever, but there are issues ... WE ARE ALMOST THERE".

- **The volume card, Home at a page, Resume and the box chooser work again.** Since 1.1.57 two of the box's ways of
  talking to the browser, the card over a page (`hud`) and running something in a page (`evaluate`), weren't the
  browser's at all: a function written between them closed it early. So the remote's volume card, the "♪ track"
  notice, a game's rest on Home, Home at its screensaver, Resume and deep links into Sofa, and Sofa's menu's way to
  the box chooser all failed (the report: "'Browser' object has no attribute 'hud'"). A test now checks that
  everything the box asks of the browser is there.
- **Home is Home, whatever is in front.** The TV's own remote typed Home into the page in front, and a site that keeps
  its keys, a page with a dialog open, the player or a game could swallow it. Now the TV's remote, a controller, the
  phone and the Sofa bar all ask the box itself: a video stops (its place kept), a game ends, and Home comes forward
  at its first page with nothing left open over it. If the box's agent doesn't answer, the key is typed as before.
- **A video pauses the music.** Starting a video (in Sofa, Live TV, Files, or a site) pauses the music an app plays
  behind it, so the two never play at once. It isn't played again by itself when the video ends (music back after a
  two-hour film would surprise): the mini player keeps it, paused, one press away. The report says when it happened.
- **The mini player stays on the screen.** With music playing, its pill went past the TV's right edge. Now it takes
  the weather's place, the tabs sit closer, and on Spotlight the brand is its skull alone, so the track's name, the
  cover and the buttons fit inside the TV's safe area.
- **The key hints have a floor of their own** at the bottom, and the rows end above it: no more hints over the Open now
  and Games rows (Home and the Games page).
- **Open now:** **Menu** on an open app offers **Back to it** and **Close it** (the ✕ was for a mouse only). And an app
  goes by its own name: Sofa's tab was "sofa-2eebdd.lo…", its address.
- **What you were watching shows on Home after Sofa** with "Ask each time" (or none picked yet): Home asks the Sofa
  last opened. It said "Open it to pick where it plays from".
- **The Browser's start page**, made for a TV: search or an address up top with Sofa Shield's state beside it; then
  **Recent**, **Most visited** (the box remembers the browser's own sites, on the box only, and **Clear recent sites**
  forgets them), picks (not the ones already on Home: YouTube was there twice), and the sites on Home. Each with its
  site's own icon in the icon style picked, not a letter. The Sofa bar gets **smaller** and **bigger** and shows
  whether Sofa Shield is on.
- **The phone remote never leaves you at a code you can't see.** The owner: "when exiting the remote on your phone,
  and coming back to it, it asks for a code, thats nowhere to be seen on the tv". A sign-in belongs to one of the
  remote's three addresses (at home, the secure one, from anywhere), and an iPhone's Home Screen icon keeps sign-ins
  of its own, so coming back another way asked again; from anywhere, its box for four numbers could never work.
  Now each phone has its own link (`?k=`), kept in its page's address, so a bookmark or a Home Screen icon signs it
  in wherever it opens; scanning the TV's code again when signed in just opens the remote. A phone that isn't signed
  in brings the code up on the TV by itself (over a video, as a line on the player), and its page says to scan it,
  or type the four numbers at home or the **eight letters** from anywhere (eight letters can't be guessed at, with
  typing resting after ten wrong ones, at home and from the internet apart). **Menu** on Home shows the code any time.
- **One way of writing the time** on every page ("5:49 AM"; it was "05:53 AM" off Home).
- **No 404 in the report** from the browser asking the box's pages for an icon (Sofa has none, so it was passed on).
- Not on a Pi yet. Tried in Chrome on a Mac (Home, Spotlight's light and full looks, the Browser page, the Store), with
  the speed tests: a press on a Pi 3's light look still draws only the ring.

## 1.1.80

Video on a Pi 3: what a report says about it, and decoding straight to the screen to try.

- **What the Pi 3 report KWMMM3 (1.1.73) showed.** The video was an HEVC 10-bit 1080p file, which a Pi 3 can't decode, so
  the Sofa on the iMac converted it to H.264 as it played: 15 s to the picture and three waits are the old iMac
  converting 10-bit HEVC at 1080p (Sofa's overnight conversion to MP4 would do it ahead of time). On the box the video
  chip decoded every frame, and 234 were dropped after it, on the way to the screen. While it played the kernel refused
  the decoder and the graphics chip their own memory (CMA, 256 MB set aside: 40 MB free, but in pieces too small),
  six times for the graphics chip, once for mpv's decoder and twice for the browser's (whose decoder then failed
  Edge Music's video), and the browser drew everything by the processor.
- **A report now says why.**
  - Each video: how mpv put the picture on the screen (its video output and context: "drawn by gpu (wayland)"; a
    software one such as wlshm can't keep up with 1080p on a Pi 3) and how many frames came late on the screen.
  - Memory and processor: the CMA the graphics chip and the decoder have, and what's free of it now.
  - The checks: how many times since the start the kernel refused them that memory (the two lines above, from its own
    log), as something to look at when it happened.
  - The browser: its graphics driver and version as it sees them, how often its graphics process crashed, and
    chrome://gpu's own "Problems Detected", read in a page of its own out of sight and closed at once: the reason it
    draws by the processor (a blocklist entry, a graphics process that wouldn't start or kept crashing).
- **Settings → Picture and sound → Decoding**, on a Pi: **Straight to the screen** (mpv's `v4l2m2m`) instead of
  Automatic (`v4l2m2m-copy` on a Pi 3, as before). The copy takes every decoded picture (3 MB at 1080p) out of the video
  chip's memory and back to the graphics chip's, 24 times a second, on a Pi 3 that was already at its temperature limit;
  straight to the screen hands the decoder's picture to the graphics chip as it is. Not the default: only a real Pi can
  show it plays (if a video shows no picture, set it back), and the next report will say how it went.
- Not changed: the browser's drawing. Whether its graphics chip can be used on a Pi 3 waits for chrome://gpu's reasons in
  the next report: turning it on while the chip's memory runs out would make that worse, and the white screen after a
  game (1.1.63) was about how the browser shows a page.

## 1.1.79

Sofa Box OS for a PC, on a USB stick.

- **Built and published beside every card.** The same box on Debian 13 for an x86-64 PC or laptop, as a 4 GB disk
  image: `sofa-box-pc.img.xz` beside the newest card, and `sofa-box-os-X.Y.Z-pc.img.xz` on each version's own release
  (from this version on). Written to a USB stick of 8 GB or more, it starts the PC from the stick and runs from it,
  keeping its settings there; its first start makes it the whole stick.
- **It starts most PCs as they come.** GRUB for newer PCs (UEFI) and older ones (BIOS), and now Debian's signed boot
  chain (the Microsoft-signed shim, Debian's signed GRUB and kernel), so a PC with Secure Boot on, as most sold with
  Windows are, starts it without a trip into its settings.
- **Proven before it's published, three ways.** GitHub starts each one in QEMU on a 16 GB stick with UEFI (and checks
  the root grew to fill it), with BIOS, and with Secure Boot on and Microsoft's keys enrolled. Nothing is published
  unless all three pass, and only beside the card from the same commit. Not tried on a real PC yet.
- **No login on it.** As on the Pi card, its user has no password and SSH is off: the image goes on people's USB
  sticks, so it has no login anyone could know. (It had one, `sofa`/`sofabox`, while it was only a test image for
  virtual machines; a test build can still have one: `tools/build-sofa-box-vm-image.sh --password`.)
- **Listed for Raspberry Pi Imager and Sofa Box Imager** under a device of its own, "A PC, from a USB stick", marked
  testing. Sofa Box Imager 0.2.0 writes it (**For a PC**).

## 1.1.78

Memory and the processor first: the box fits itself to the board it's on, and gives back what it doesn't use.

- **A film over Home leaves 347 MB free on a 1 GB box, not 147.** Measured on a stand-in for a Pi 3 (a Linux VM with
  four cores and 1 GB, Debian 13's Chromium 156 under cage, the box's own flags, the real agent and This box's Sofa
  playing a 15.5 Mbit/s 1080p film from it). Not on a Pi yet. The same steps on 1.1.73 and on 1.1.78, free memory
  (MemAvailable) in MB:

  | | 1.1.73 | 1.1.78 |
  |---|---|---|
  | Home | 466 | 501 |
  | Sofa open | 311 | 376 |
  | and an app | 261 | 310 |
  | and a second app | 215 | 327 |
  | back on Home | 260 | 353 |
  | half a minute later (the apps closed, since 1.1.70) | 336 | 468 |
  | a film playing over Home | **147** | **347** |

  The kernel's cache is in that figure and runs differ by 20 to 30 MB. The processes themselves, during the film:
  mpv 265 MB to 166, the agent 74 to 44, This box's Sofa 41 to 29 (Sofa 1.5.8), the browser's pages one process
  fewer. (The same steps on 1.1.70, before 1.1.72 and 1.1.73: 148 to 236 MB during the film.)
- **The player reads ahead by the box's memory.** mpv read 120 MB ahead (and kept its own 50 MB behind) on every box:
  that film held mpv at 265 to 284 MB on the 1 GB stand-in. Now 1 GB: 48 MB ahead and 16 behind (25 s of such a
  film, a minute of most): **165 MB**. 2 GB: 96 + 32; 4 GB: mpv's own 150 + 50; more: 256 + 64. Its decoding threads on a
  Pi 3 or older are the cores it has (four was written in: a Pi Zero or a Pi 1 has one).
- **One page fewer in the browser.** A newer Chromium makes the address bar's pop-ups as pages of their own at its
  start (`chrome://omnibox-popup`), even in kiosk mode, where there is no address bar: one renderer, **34 MB** on the
  stand-in (measured at Home on its own; one renderer fewer at every step above). They're switched off on every box
  (`WebUIOmniboxPopup`, `WebUIOmniboxAimPopup`, `WebUIOmniboxFullPopup`, `PreloadTopChromeWebUI`); the box's own bar
  is its own. A Chromium without them ignores the names.
- **The agent gives back what it frees.** After a visit to Sofa (its pictures come through the agent, a thread each)
  the agent sat on 78 MB, of which Python used 8 (tracemalloc): glibc keeps freed memory for later. Fewer of its
  arenas (`MALLOC_ARENA_MAX=2`) made it 73; handing it back (`malloc_trim`) every five seconds, **37**. That's in
  (in the steps above: 77 to 45). This box's Sofa does the same (Sofa 1.5.8): 40 MB to 28 on the stand-in.
- **It holds up over an evening.** Eight rounds of Sofa, two apps and back to Home, on the stand-in: on 1.1.73 the
  agent grew every round, 75 MB to 128 (about 7 MB a round: hundreds over a day of use), and five times the browser
  didn't answer the agent in time ("the browser didn't answer Target.createTarget": an app didn't open). On 1.1.78
  the agent stays at 43 to 47 MB, This box's Sofa at 25 to 29 (Sofa 1.5.8), and nothing failed. What a request
  leaves in a reference cycle waited for Python's cycle collector, which ran seldom; it runs once a minute before
  the trim now. Free memory after each round: 306 to 340 MB on 1.1.73, 376 to 444 on 1.1.78.
- **Short of memory, the apps behind Home close at once.** Below a tenth of the box's memory free (100 MB at least),
  an app out of sight behind Home closes now, not after its half minute; never Home, Sofa, the page in front or one
  that plays. Said once a minute at most, in the journal and a report: the free memory, who holds it, what closed.
- **A report says what the memory and the processor are doing** (`== Memory and processor`): the memory and what's
  free, the compressed memory (zram) in use, how often anything waited for memory lately (Linux's PSI); who holds it
  (the browser's pages, its graphics, the browser, the player, the agent, Sofa on this box, the screen; each group's
  fair share, PSS); the times it ran low and what was closed; the processor by name ("4 x Cortex-A53" on a Pi 3,
  "4 x Cortex-A76" on a Pi 5), its cores and load, a VM's name; what decodes video (the Pi's `bcm2835-codec-decode`,
  `rpi-hevc-dec`; a PC's VA-API by maker); and how the player is set for this box. The `board:` line has the same.
- Looked at and left alone: Chromium's memory-pressure signal through DevTools (`Memory.simulatePressureNotification`,
  every page) freed nothing on the stand-in (+8 MB, noise), and Chromium used under 5% of a core while a film played
  over Home, so Home isn't put to rest for films.
- `SOFA_BOX_LOW_MB` sets the low mark (for tests); `SOFA_BOX_PROC` points the hardware's files at a stand-in tree.

## 1.1.77

The Games page, as a store. Tried on the Pi 3 B+ with 1.1.73, it looked outdated: a wide grey bar across the top
with a line half hidden behind the header, flat grey cards with a small icon and two lines of text, and the hints
drawn over them. Home's own Games row, with real pictures of the games, already looked better.

- **The game the remote is on is behind the page**: its photograph playing itself, big, with its name, a line about
  it, and who plays and with what ("1 or 2 players", "Controller or keys", "Plays on the box, no internet needed"),
  in Spotlight's way. On a Pi 4, a Pi 5 or a PC the picture drifts slowly; on a Pi 3 it stands still and changes once
  the remote rests, so a press draws only the ring, as on Home.
- **Rows like a console's store**: Continue (what was played last on this box, newest first), New on the box, Two or
  more players, The box's own, the games from Debian on the box, Get it free (with each one's size, or the Pi it
  needs), Controllers (look for one and pair it in the same row; the how-to for Xbox, PlayStation and 8BitDo over the
  picture), and Remove a game (with the space free).
- **Big pictures, small files.** A row's pictures are copies at a tile's size on the TV (640 × 360, 8 to 41 KB each,
  in `home/art/games/small/`), loaded by the browser as they near the screen; the full 1280 × 720 photograph is only
  the one behind the page. The games from Debian, which have no photograph, get a poster: their icon on their colour,
  their name in the theme's own type.
- One clock in the top bar, and the rows end above the hints at the bottom, so nothing is drawn under them.
- `games.json` says for each game how many can play together and when it came to the box (`players`, `added`), and
  the box passes both on for the games from Debian too.
- From a Mac's headless Chrome, not the box: on a Pi 3's look a press on the page drew no row again (the same test as
  Home's), and the browser fetched the 13 small pictures (about 260 KB) in the first second, since every game is in
  one of the top rows. How it feels on a Pi 3 is still to be tried.

## 1.1.73

Home is Spotlight: the TV's own kind of home screen, picked by the owner from a live mock-up of three.

- **The picture behind Home is whatever the remote is on.** The show you were watching (Sofa's own picture of it), a
  game playing (each of the box's thirteen web games, photographed playing itself), or an app's own icon, big, on its
  colour. Its name and a line about it sit over the picture: what to resume and where you were, what a game is, what
  an app does. The rows below: Apps, Continue watching, Open now, Plugged in, Games.
- **The page itself never scrolls.** The row the remote is in comes up to its line under the words, and moves sideways
  in its own row, as Classic's rows did.
- **The top bar's right end:** the weather, the time, and the music an app is playing (the mini player of 1.1.70: its
  cover, the track, previous, play or pause, next).
- **The box's own apps and EdgeVenture's have new icons, in five styles** (Settings → Home screen → Icons, each shown
  with three of its icons): **Glossy**, the default, real-looking objects with shine and depth in the spirit of an old
  Mac's desktop (a pink leather sofa, a CRT with a sunset on its screen, a glass globe, gears, a vinyl record, a cut
  gem, a perfume bottle, a porcelain toilet); **Drawn**, an ink tile with bone lines and a mark or two in phosphor green
  and hot pink; **Sticker**, die-cut street stickers; **Phosphor**, the lines lit like a green screen; **Pixel**, 16 by
  16. Or **the apps' own**, as before. For Sofa, Live TV, Browser, Store, Games, Files, Settings, Edge Music, the LJ
  apps, EdgeVenture and Glossy Gold Toilet, in Spotlight and Classic both.
- **Every other app fits the style too, its logo untouched.** Netflix, YouTube and the rest keep the icon from their
  own site, set in the style's housing: a glass tile with gloss and a shadow (Glossy), an ink tile with a bone outline
  (Drawn), a die-cut bone sticker (Sticker), a green screen with scan lines (Phosphor), a pixel frame (Pixel). An app
  with no icon gets its first letter on its colour, in the same housing. On Home, in the Store, and in the picture
  behind Spotlight; the apps' own (the sixth choice) shows them as before. Each logo is the company's own: nothing of
  theirs is redrawn.
- The icons are pictures, drawn and baked on a computer (`tools/box-icons/`, `build.py`): a Pi shows a 192-pixel picture
  per tile and a 512 one behind Home, and draws none of the gloss, glow or shadow (1.5 MB for all of them, with the
  housings). A press on a Pi 3 still draws only the ring.
- **On a Pi 3 (the light look)** a press still draws only the ring around the tile it reaches (two pieces at most, as
  1.1.62 made it). The words and the picture are drawn 1.2 seconds after the remote rests, once: about 37 pieces, in the
  layers that were there already. Moving along a row never waits for a picture. A Pi 4 or 5 draws them at once (0.18 s)
  and fades one picture over the other; the picture behind lets go of its memory once the new one is up.
- **Classic is a choice:** Settings → Home screen → Layout. It is the Home before this one, with the new icons.
- Not on a Pi yet. Tried in Chrome on a Mac in both looks with a stand-in Sofa.

## 1.1.72

Frames as even as they can be on the screen there is. The owner found 40 frames a second on a 40 Hz screen looks very
smooth: it does because every frame stays on the screen the same time. That is what this is about.

- **Every rung's frames are the same number of the screen's refreshes apart.** The engine's governor learns the
  screen's refresh from every one and draws a frame every so many refreshes, held once chosen. On a 60 Hz TV, as the
  box has, nothing changes: one refresh a frame at 60, two at 30, as before. On a 144 or 240 Hz screen (a PC) the
  fixed 4 ms it allowed used to tip frames into the refresh before: three refreshes, four, three. Counted by
  arithmetic, not on a screen: every rate from 50 to 240 Hz even now.
- **A rung at 40 a second, only on a screen that shows 40 evenly** (a multiple of 40: 80, 120, 160, 240 Hz), between
  the 30s and the 60s: a box too busy for 60 there goes to 40 before 30. Never on a 60 Hz screen, where 40 would be
  one refresh, then two. On such a screen what a game kept for its rungs is dropped once, as a new ladder's is (the
  box's own screen is 60 Hz: nothing kept there is dropped). Tidewing, Ironmaw and the seven games on the 2D engine.
- **Gloamwell goes to a steady 30 when 60 runs late**, instead of 60 with frames missing: once its fewest extras
  still run late, every other refresh, two refreshes each frame on a 60 Hz TV. Back to 60 when a frame's own work is
  under 45% of a refresh for eight seconds, not after 60 ran late there twice. Its report line says "at 30".
- **Gloamwell's stand-in measure is the engines' now.** Its `#slow` made the browser finish drawing each frame (a
  pixel read back) and waited that out twenty times too: it read 13 to 20 frames a second as a stand-in Pi 3, where
  the others read 60. Measured the engines' way, it holds 60 there (59 a second, 3 late frames of 590).
- **"Late" means late.** A game's line for the report counted every frame of a steady 30 as late (anything over
  25 ms); now a frame is late when it comes a refresh or more after its time. The measuring tool also says how many
  frames were the same number of refreshes apart.
- Nothing here has been seen on a real Pi or a 120 Hz screen: the counts are arithmetic and a Mac standing in for a
  Pi 3.

## 1.1.70

Back on Home, the apps behind it give the box back.

- **What was there.** An app left behind Home was put to sleep after a second and a half: no scripts, no timers,
  no drawing, so no processor. That part worked. But asleep it kept its memory and its share of the graphics chip,
  because its process was still running, until the owner closed it from **Open now** or opened a third app. On a
  Pi 3 with 905 MB that is most of what a game or the next app needs.
- **Now** an app that has been out of sight for a while is closed, and its process ends: half a minute on a small
  box (the light look: a Pi 3, or 1 GB), five minutes on a bigger one. Opened again sooner, it's as it was left, so
  a wrong press of Home costs nothing.
- **Never** Home, Sofa (it listens for a phone's Play on) or the page in front, and never an app that's playing
  something you can hear: music carries on behind Home as before. One that stops playing goes after its time too.
- **In a report**: `apps closed behind Home`, with each app, how long it had been out of sight and the memory free
  before and after (the kernel's own figure). The journal gets the same line as it happens.
- **Open now** on Home says so: what's playing carries on; the rest close by themselves after a moment.
- Measured in Chrome on a Mac with a stand-in app holding about 150 MB (not a Pi: see the pull request for the
  table). Asleep: the app's process still there with all its memory, no processor. Closed: the process gone.
- **A game closed behind Home still says how it ran.** The box's games write a line for the next report as their page
  goes (`tidewing ran: …`). A page closed while asleep is woken first, so it does, and what a page says as it goes
  keeps its app's name in the report (it was down as "?").
- `SOFA_BOX_LEAVE_AFTER` sets the time in seconds (0 leaves apps open), for tests.

The mini player: music from an app, while you do anything else on the box.

- **On Home**, under the clock: what the app behind it is playing (the cover, the track, the artist), and its own
  buttons: previous, play or pause, next, and Open. OK on one presses it in the app.
- **On the phone remote**, at the top: the same, with previous, play or pause and next. While a game has the TV,
  the phone is the mini player.
- **Over anything else** (the browser, Sofa, an app, the box's own games in the browser): a new track is said for a
  moment at the top right, the way a TV shows its volume. Not over a video.
- **For any music app that tells the browser what it plays** (the Media Session most web players fill in for a
  phone's lock screen): Edge Music, if it does, and the rest. The box reads what the page says and presses the
  buttons the page gave the browser; a page without its own pause is paused by the box. No app's own code was
  needed or copied.
- Edge Music's own site didn't answer while this was made (its tunnel was down), so it wasn't tried with it: tried
  with a stand-in music page in Chrome.

Music carries on, and a report says how sound and video went.

- **Music from a music app kept playing only if the app used a player on its page.** The box asked a page for its
  `<audio>` and `<video>` and found none in an app that plays through a player made in script (`new Audio()`) or
  through Web Audio: a second and a half after Home, the app was put to sleep, music and all. Now every player is
  noted as it starts and every Web Audio source while it sounds, so those apps count as playing: not put to sleep,
  not closed behind Home. Web Audio counts only on a page that says what it plays, so a game left behind Home (its
  sound is Web Audio too) still sleeps and closes, and a muted preview that played isn't taken for music.
- **Music carries on under a game.** A game started closed the apps behind it on a small box and put the rest to
  sleep. An app that's playing something you can hear is left as it is now, on a small box too.
- **How each app's sound went**, in a report (`== Sound in the apps`): players started, how many times the sound
  stopped to wait for more to arrive (and the longest wait), stalls, errors. A track that "stutters every so often"
  shows there as waits (the network, or the music's server, couldn't keep up) or doesn't (then it's the box).
- **How each video played**, in a report (`videos played`): a file, a video Sofa converts, or a channel; seconds
  until the picture moved; the codec, size and frame rate; whether the video chip or the processor decoded it; the
  bit rate; frames dropped; and how many times and how long it waited for more to arrive. No titles. For a show that
  "keeps lagging and stuttering, also takes longer to initially play", a report sent while it plays now says which.

## 1.1.69

A skip every few seconds on a screen that is nearly, but not exactly, 60 Hz: put right.

- **What 1.1.68 did there.** To run at real time on any screen it carried all of a frame's time from one frame to
  the next. On a screen a little off 60 Hz that is right to the second, and every few seconds the carried time adds
  up to a frame that takes two steps of the game (or none): at 59.94 Hz (a TV's NTSC modes) once every 17 seconds,
  at 59.79 Hz (1366 × 768 panels) every 5, at 60.32 Hz every 3. The loop before 1.1.68 was even on those screens
  (and a tenth of a percent slow, which nobody sees).
- **Now** a frame whose own length is a whole number of steps, to within 1.5%, takes exactly that many: a screen
  that's 60 Hz or nearly runs on its own beat, the same steps every frame, at most 1.5% off real time. Any other
  frame's time is still carried, so 50, 65, 72, 75, 90, 100 and 144 Hz screens run at real time as in 1.1.68.
  Tidewing, Ironmaw and the seven games on the 2D engine.
- **A clock that wobbles.** What frames off the beat leave carried, a frame on it lets go of a twentieth of a step
  at a time. Left alone it wandered until a frame took two steps or none, on a 60.000 Hz screen too, once the time
  the browser hands a frame was off by a tenth of a millisecond (found reading this change before it went in: 63
  uneven frames in ten minutes there, 1,460 at half a millisecond, where 1.1.68 had none). Dropping it all at once
  would have run a 75 or 90 Hz screen slow after every hitch that happened to land on the beat.
- From arithmetic, not from a screen: ten minutes of frames at each rate, the page's clock rounded as the browser
  hands it over. 59.79, 59.89, 59.94, 59.95, 60.02 and 60.32 Hz: the same steps every frame, 99.65 to 100.53% of
  real time (1.1.68: 70 to 190 uneven frames in the ten minutes). At 60.000 Hz with each frame's time off by up to
  half a millisecond (a normal spread), late only, or in whole milliseconds with every other frame drawn: the same
  steps every frame, as 1.1.68. At 59.94 Hz off by half a millisecond: none uneven (1.1.68: 1,232). The owner's box
  sets 1920 × 1080 at 60.000 Hz.

## 1.1.68

Two defects in the games' engine that came in with 1.1.64 (and reached Ironmaw in 1.1.66), found by reading it.

- **A game ran slow or fast on a screen that isn't 60 Hz.** The loop rounded a frame to a whole number of steps when
  it was within a fifth of a step, and dropped what was left over: Tidewing and Ironmaw ran at 83% of real time on
  a 50 Hz screen, 120% at 72 Hz and 125% at 75 Hz (60, 59.94, 90, 120 and 144 Hz were right). Time is carried now,
  never dropped, so a game runs at real time on any screen; a 60 Hz screen still gets exactly one step every frame
  however its clock wobbles. The 2D engine's loop had a milder form of the same (wrong between 52 and 70 Hz, 50 Hz
  right) and uses the same steps now.
- **A rung kept for a box was read back on a ladder it wasn't kept on.** A game keeps the rung its governor settled
  on and how high it may go. 1.1.64 and 1.1.66 changed both ladders, so a box that had played Tidewing before came
  back on the old numbers: a Pi 3 at 640 × 360 and 30 a second, never over 480 × 270 at 60, where it should start at
  640 × 360 and 60. What's kept says which ladder it's on now and is used on no other; the box's test result is
  still used. A freshly written card has nothing kept and wasn't affected.
- Both are pinned by tests: the speed at 50, 59.94, 60, 72, 75, 90, 100, 120 and 144 Hz, and an older version's
  kept rung on a Pi 3 for both ladders.
## 1.1.67

Every one of the box's own games says how it ran, for the next report.

- **The 2D games and Gloamwell say how they ran.** Tidewing and Ironmaw already did (1.1.64, 1.1.66). Now every
  game on the 2D engine (Cinder Knight, Cosmic Cascade, Micro Drifters, Neon Brawler, Rune Tactics, Shadow Heist,
  Void Drifter) and Gloamwell, which has an engine of its own, write one line every five minutes of play and when
  the game is left: the frames a second it held, the lowest second, how many frames ran late, the worst, and the
  look it settled on. On the box only, never while a game plays itself. Settings, Help, Send a report takes them
  along: it's the only measure there is of a real box.
- **Nothing was made faster here, on purpose.** Measured as a stand-in Pi 3 (a Mac, the game's work made 20 times
  as long: not a Pi's numbers), the seven games on the 2D engine hold 60 frames a second with nothing late, and
  none lays anything of the page over its picture. Gloamwell read 20 a second there, but that was the stand-in, not
  the game: its own slow-down waits for the browser to finish drawing each frame and counts that 20 times over too,
  which the other games' doesn't. Its script is half a millisecond a frame on the Mac, and it fills 2.3 screens of
  its picture a frame, less than half of what Cinder Knight does. Whether any of them is slow on a Pi 3 is for the
  Pi to say, and now it will.
- The measuring tool counts a 2D game's filled pixels where they land on its canvas (a picture of the whole map
  drawn at an offset was counted whole: 7.4 screens a frame for Gloamwell where it fills 2.3), and takes the game's
  own canvas for the size of its picture (it took one the engine makes aside to ask the GPU what it is).

## 1.1.66

Ironmaw, and the engine's software renderer under it (Low3D's Ray). On a real Pi 3 B+, 1.1.60: "def need even more
optimization, more settings options but also more optimization". Every number below is from `tools/games-bench.mjs`
on a Mac standing in for a Pi 3 (WebGL 1 only, the box's screen size, the game's work made 20 times as long): none
is a Pi's.

- **Nothing of the page lies over the game any more.** Its health, armour, weapon, keys, messages, the words in the
  middle, the map, the cross, a hit's mark, the arcs that say where harm came from, the flashes of colour, the frost
  at the edges, the arena's score, feed and board, and each player's numbers on a split screen were all pieces of
  the page over the canvas: 2.07 megapixels for the browser to lay over the game at 1080p, every frame. They're
  written on the game's own canvas now, with one draw call, and laid out again only when one of them changes.
- **The picture and its canvas are two sizes.** The canvas is 640 × 360 on a Pi 3 whatever the picture's size (540
  lines on a Pi 4, the screen's own elsewhere), so the numbers stay sharp over a small picture, and the GPU is asked
  for one look at the picture for each of the canvas's pixels (it was five, glow or not). Each pixel of the picture
  is shown as a crisp block at any size, so the picture no longer has to go into the screen a whole number of times.
- **Pixels are given up before frames.** Ten rungs: 192 × 108 and 240 × 135 at 30, then 192 × 108, 213 × 120, 240 ×
  135, 267 × 150 and 320 × 180 at 60, then 384 × 216, 480 × 270 and 640 × 360 at 60 with the glow. A Pi 3 starts at
  240 × 135 and 60 and may climb to 320 × 180 (before, every rung under a Pi 3's top one was 30 a second: 213 × 120,
  256 × 144 and 320 × 180, with 320 × 180 at 60 only for a Pi whose test was quick).
- **Far-off floors and ceilings don't crawl.** A texture goes over to smaller selves of itself with distance (blocks
  of 2, 4, 8 and 16 texels of one colour from its own palette; lights stay lights), picked once a cell, at no cost a
  pixel.
- **Options, Picture and speed.** A quality set: Tuned to this box (the light set on a slow box, the full one on the
  rest), Light, Full, or My own. The picture's size (192 × 108 to 640 × 360) and frames a second (30 or 60) held, or
  left to the box. The glow, light from shots, sparks and debris, marks left on walls, steam and snow, dark
  corners, crisp or smooth pixels, drawing on every core or one, and a frame rate counter (the rate, the picture's
  size, the rung, the work a frame). Kept on the box; worked with a controller or the TV's remote like every menu.
- **Less for the collector.** Made on the script's heap in a level: 1.1 to 1.2 megabytes a second at 30 frames
  (37 to 41 KB a frame) before, 0.27 to 0.47 at 60 frames (5 to 8 KB a frame) now; in the arena with seven bots, 2.1
  megabytes a second before and 0.95 now. More than half of the old figure was the helpers' strips copied a row at
  a time (540 small things a frame): they're copied a pixel at a time now, the lists sent to the helpers go again
  instead of being made anew, and the game's own frame makes no camera, no closures, no regular expressions, no
  lists for an enemy's four ways and no search through the doors. The page's collector comes round 22 to 37 times
  a minute in a level (it was 37 to 45), 67 in the arena (82).
- Menus in the box's colours (ink, bone, green, pink), each block a small layer of its own with nothing behind it; the
  picture under a menu is darkened in the canvas, and under every menu but the title it stands still (nothing is
  drawn or sent to the screen). A **Games check** button on This box, and a level's or a match's end says how the
  game ran for the next report.
- Under a menu that draws nothing the governor no longer judges the frames (it climbed the ladder there, found the
  top too much when play went on, and kept off it for good): Tidewing's menus too.
- The harness tells the page's collector pauses from its workers' (each helper has a collector of its own) and sums
  what the script made on its own heap (`--alloc`). Its memory line is the browser's own count, and for the old Ironmaw it read
  7.2 megabytes a second in every scene: the picture's own size 30 times a second (the strips counted on their way
  to and from the helpers, as far as could be told), not garbage. The sampler's sum is the figure to go by.
- **Not proven on a Pi.** After a card is built: play a level, then Ironmaw, This box, Games check, then Settings,
  Help, Send a report. The report's `ironmaw ran:` and `Games check:` lines say what the Pi held.
## 1.1.65

Sofa Craft with an Xbox controller over Bluetooth. On a real Raspberry Pi 3 B+ (1.1.60) the game loaded and you
could walk around, and that was all: the camera wouldn't turn and nothing could be mined.

- **The cause.** The box turns a controller into the keys and the mouse a game wants. An Xbox Wireless Controller
  over Bluetooth is read by the kernel's plain HID driver, which puts its right stick on the axes Z and RZ and its
  triggers on "gas" and "brake"; the same controller on a cable (and every controller the box had been tried with)
  has its right stick on RX and RY and its triggers on Z and RZ. The box took Z and RZ for the triggers always. So
  the right stick turned nothing, and a stick at rest, the middle of its range, was two triggers half pulled: dig and
  place both went down at the first twitch and stayed down. Walking worked; nothing else could.
- **A controller's own layout is read when it's found**, from what it says it has (never from where a stick is at
  that moment: one may be held as it connects). No RX or RY, but Z and RZ, and triggers somewhere else (their own
  axes, or buttons) or Z and RZ with nought in the middle of their range: that's a right stick, and it's read as
  one, in a game and on Home (where it had been the volume). A controller laid out the usual way is read as it was.
  The box's journal says which it found ("its right stick on Z and RZ").
- The cause is from reading the kernel driver's mapping and the box's code, not from the owner's controller on the
  box. The tests use this controller's layout (before: both mouse buttons down with the stick at rest, no camera;
  after: the stick turns the camera, RT digs, LT places). Not tried on a Pi or with the real controller.

## 1.1.64

Tidewing, and the engine under the box's 3D games (Low3D). On a real Pi 3 B+, 1.1.60: "looks like shit and runs like
shit". It was given a Pi 3 as a 320×180 picture smoothed up to the TV, at 30 frames a second by design, its sea one
flat blurred texture. Every number below is from `tools/games-bench.mjs` on a Mac standing in for a Pi 3 (WebGL 1
only, the box's screen size, the game's work made 20 times as long): none is a Pi's.

- **Tidewing is drawn another way.** A sky painted for each water (a big barred sun at dawn and dusk, a moon and
  stars, a gale's cloud, far ridges), a sea with nets of light drifting on it, glints towards the sun and foam coming
  in to the shore, and mirror images in the water: the sky, the islands, the gates and the skimmers. Shadows fall
  across the land and the sea (worked out once, as a water loads). The gates are lit masts, the next one marked in
  pink; wakes are two arms of foam; the whole map is drawn, with no wall of fog 170 m off.
- **On a Pi 3: 640×360 shown crisp (each pixel 3 × 3 of the TV's), made to hold 60 frames a second.** Every rung
  of the engine's ladder but the lowest two holds 60 now; when frames run late it's pixels that are given up first
  (360 lines, 270, 216), then frames at a good picture. A Pi 4 or 5 gets more lines.
- **The race's numbers are drawn in the picture** (place, lap, time, the boost, the speed, the little map), in ink,
  bone, green and pink, and the menus with them. Nothing of the page lies over the race any more: in 1.1.60 its
  numbers were a layer the size of the screen that the browser put together again every frame at the TV's size
  (2.1 megapixels a frame; the game's own picture was 0.06). A menu's blocks are each a small layer, the picture is
  dimmed behind them in the canvas, and a menu that covers the picture stops the game drawing.
- **Fewer stutters.** The frame's own code makes a third to a half of the garbage it did (0.14 to 0.32 MB of script
  memory a second in a race, where it was 0.48 to 1.24), so the collector stops the game 7 to 22 times a minute
  where it was 30 to 52, and every shader is made while a water loads, not at its first use in the middle of a race.
  A frame that comes a whole number of steps after the last takes exactly that many (never none and then two).
- **Low3D** (`games/low3d.js`, `games/ENGINE.md`): light baked into a still world's colours (`Mesh.light`), a sky
  dome and painted skies (`Kit.sky`), water with mirror images (`GL.water`, `GL.mirror`), every see-through thing in
  one mesh (`GL.fx`), what's written on a game in its canvas (`UI`, with the pixel font Low2D writes with), high
  ground behind its cliffs as big triangles (`Land.inner`), a picture sized to the screen divided by a whole number.
  `ENGINE.md` says what costs a Pi 3 time and what makes garbage, with the numbers.
- **`tools/games-bench.mjs`**: every page game's scenes measured the same way each time (frame times at the median,
  95th and 99th percentile and the worst, the work a frame, draw calls, triangles, fragments shaded, garbage and
  the collector's pauses, the layers over the picture), for before and after.
- **What the games check finds goes with a report.** The graphics check and its games check
  (`127.0.0.1:8091/box/games/probe/` in the box's browser) say their results where "Send a report" picks them
  up, and Tidewing and Ironmaw say how they ran when they're left: until now no report held a game's frame rate.
- No medals: places are written out (first, second, third), player two is pink.
## 1.1.63

The white screen after a game. On a real Raspberry Pi 3 B+ (1.1.60) the box had to be unplugged three times in an
hour: leaving Sofa Craft, opening Flare, leaving Neverball. The TV was white; the controller and the remote were
connected and did nothing.

- **The cause, found and removed.** When a game started, the box froze every page in its browser, Home too, in front
  as it was. To freeze a page the browser first marks it hidden, and waking it afterwards doesn't mark it shown
  again: only another page coming in front of it and going does. So after the game Home's scripts ran, the remote's
  keys reached it, the box's own check said it was fine, and the browser drew nothing: white. Reproduced with the
  card's own screen (cage 0.2.0) and Debian's Chromium 156 in a container, with the screen's own picture as the
  witness; the same run without the freeze keeps Home's picture throughout. Home is no longer frozen, and neither
  is whatever page is in front. Home stops its own asking around while a game is open instead, so the game still
  has the box. A game that fails to start gives Home back at once (it left the pages resting).
- **After a game, the box looks at the TV, not at the page.** It takes the screen's own picture (a tenth of the size,
  kept nowhere) and asks the browser whether it's showing the page. If Home isn't there (one flat colour that isn't
  the page's own, or a page the browser has down as hidden) it's brought back by steps, each looked at again:
  another page in front and back, the page loaded again, a new Home, and last the whole browser again. What was
  wrong and what was done is in the next report. The old check asked the page whether it had anything in it; a white
  Home said yes.
- **Home held for 4 seconds starts the TV's screen again**, from anything: the Xbox or PS button, Home on a remote
  or on your phone's remote, or five quick presses of Home on a TV's own remote (which only ever says "pressed": the
  daemon that reads the TV's remote counts them itself). It needs nothing of what's on the TV: the daemons read the
  buttons themselves and ask systemd. In a game, Home held still leaves the game first.
  Settings → Help and the phone's remote say so. No more unplugging.
- A report says how each game ended, whether the TV's screen was started again by hand, and what the TV shows now.

Proved in the container and in tests; **not on a Pi yet**. The picture of the screen needs `grim`, new on the card
(and added by an update); without it the box goes by the browser's word alone.

## 1.1.62

Moving around Home and Games on a Raspberry Pi 3 (the light look). On a real Pi 3 B+, 1.1.60: 16 of 39 presses on Home
took a tenth of a second or more to show, and nine tenths of that time was the browser drawing.

- **Moving the focus no longer draws the row again.** The tile in focus used to grow, change its background and come
  in front of its neighbours. Coming in front changes the order a row's tiles are painted in, and the browser then
  drew every tile after it again: the whole visible row on every press, the whole width of the page on Games. In the
  light look the tile now stays exactly as it is, and its ring is a small layer of its own, put over it. Counted in a
  browser here (the pieces of the page drawn again before the press shows): Home, along a row, 16 a press before and
  1 now (the ring); Home, to another row, 14 and 1; Games, along a row, 27 and 1. What a press costs now is what a
  scroll newly brings onto the screen. The ring is the app's own colour, as before; the tile no longer grows.
- **The full look (a Pi 4 or 5, a PC) is the same to the pixel.** Its rules are as they were.
- **Settings: the list's highlight moves first**, and the pane beside it is drawn once the highlight has been shown.
  On a slow board the two could land in one frame.
- **A report tells moving from OK**: under each page, "moving: 31 presses, 9 slower than 0.1 s, slowest 0.24 s; OK: 6
  presses, …". An arrow that's slow is the page drawing too much; a slow OK is whatever it opens.

Not measured on a Pi yet: the counts above are from Chrome on a Mac, whose graphics chip is nothing like a Pi 3's.
The next report from the Pi says what it's worth there.

## 1.1.61

The setup, from what a 1.1.60 card did on a real Raspberry Pi 3 B+ (2026-11-11: it set up and worked, "a bit buggy").

- **The phone asks for the Wi-Fi's password in the middle of the screen.** Pick your Wi-Fi in the Setup Assistant and
  a sheet opens over the list, in the middle of what the phone shows with its keyboard up, with the field ready to
  type in. It was a box under the list, at the bottom of the page: on an iPhone that's where the keyboard's bar sits,
  with "Passwords" on it. The field is plain text now and nothing about it says "password" to the phone, so no saved
  passwords and no "Use Strong Password?" come up; what you type shows (Hide covers it), so a slip is seen before
  Join. Curly quotes, long dashes and "…" that a phone's keyboard puts in are put back as typed.
- **After Join, one path.** The same sheet says what happens next: the box is joining, your phone goes back to your
  Wi-Fi, and either the page carries on by itself or one last code on the TV is scanned. A wrong password comes back
  to the phone too, in the sheet, with what was typed there to put right (the page went on saying "the box is
  joining"); the TV keeps saying why once the box's own Wi-Fi is back (it said so for a few seconds only).
- **The TV doesn't lose its place when the box's clock is set right.** A new card's clock starts weeks behind (the
  day its system was made) and is set right when the box is first online: seconds after it joins your Wi-Fi, in the
  middle of the setup, 36 days at once on the Pi. The TV took "joined a moment ago" for "a month ago": the setup's
  last step turned into the plain first code ("scan with your phone's camera, or open … and type …"), and the
  remote's secure address was taken for gone, so the code on the TV could change under the phone's camera. The box
  now keeps its "how long ago" on a clock that never jumps, on the TV's page too, and asks for the remote's secure
  address every 5 seconds just after joining, as it was meant to.
- **After the join the TV says what happened, then what to do, once:** "✓ The box is on <your Wi-Fi>", then "Last
  step: scan this with your phone's camera", then "✓ Your phone is the remote, and the box is online" with all four
  steps ticked. With the Sofa Box service out of reach, the plain code shows after a minute (it was five minutes with
  no code at all).
- **Sofa is looked for as soon as the box is on your Wi-Fi**, and every few seconds for two minutes. By then the
  box had gone down to a look a minute, so Home could open after the setup without the Sofa that was there.
- **The box's own Wi-Fi starts once.** It went up, and three seconds later down and up again with its address
  server (NetworkManager's hotspot command, then two changes that needed a second start), just as the TV showed the
  code to join it. It's made whole, then started; the TV shows its code only once it's up.
- **Short of power: the setup says so**, between Back and Next, as soon as the Pi records it (looked at every 15
  seconds until the setup is done). A weak supply shows in the first minutes, when the Wi-Fi starts sending; Home
  said so only after the setup. A report's first lines now say it in words: what happened, whether it's still
  happening, what to do.

## 1.1.60

- **Sofa Box OS on other hardware** (docs/hardware.md): an old PC or laptop, a mini PC, a virtual machine, another board.
  - `install.sh` tells a Raspberry Pi from the rest (its boot files, its apt archive, its name in the device tree, its
    tools; `SOFA_BOX_HARDWARE=pi|other` by hand). A Pi gets exactly what it got: every new line is inside one block that
    runs only elsewhere, and the card's build is untouched.
  - **Plain Debian 13 (Trixie), x86-64 and arm64:** `other-hardware.sh` adds what Debian has in place of the Pi's parts.
    VA-API decoding for mpv and Chromium (Intel and AMD graphics; `/etc/chromium.d/sofa-box`), Debian's firmware packages
    for a laptop's Wi-Fi, graphics and sound where apt has them, and HDMI-CEC only through a Pulse-Eight USB adapter
    (the CEC service waits for a `/dev/cec` instead of restarting for ever). Debian 13's Chromium dies at its start
    without a `~/.config/chromium/Crash Reports` folder, so the box's user gets one; in a VM Chromium draws with its own
    software renderer. No power or heat note without the Pi's record; About says which system the box is built on.
  - **`sudo sofa-box widevine`** (x86-64): Widevine for the DRM apps from Google Chrome's own package, into where Debian's
    Chromium looks. A chosen step, never part of an image; `sofa-box doctor` says whether it's there, and what the graphics
    chip decodes.
  - **A virtual-machine image** (`tools/build-sofa-box-vm-image.sh`): Debian 13 from Debian's archive, GRUB for UEFI and
    BIOS on one disk, the very same `install.sh --image` as a card; the root grows to the disk, SSH keys are made on each
    machine. GitHub builds it and boots it in QEMU both ways (`.github/workflows/sofa-box-vm.yml`), proving the box's
    helper, Sofa on the box, the TV's screen and the phone remote answer, with the console logs as the run's artifact.
    Nothing is released. The same `.img.xz` written to a USB stick starts a real PC.
  - The hardware guide also assesses other boards (Orange Pi 5 and 3B, ROCK 5 and ZERO 3, Libre Computer, Banana Pi,
    Android TV boxes, NUC-class mini PCs, Macs under UTM) from the vendors' and distributions' documentation, with
    sources and dates, and ends with the capabilities matrix by platform, claiming only what is proven.

## 1.1.59

- **Licence.** Sofa, Sofa Box OS and the box's own games are now under the PolyForm Noncommercial License 1.0.0
  (copyright EdgeVenture): free to use, change and share for noncommercial purposes, at home above all; selling
  boxes or services built on them needs EdgeVenture's licence. Credits and licences (Settings → This box → About)
  says so for the three Sofa entries; every other part on the card keeps its own licence, as before. Cards before
  this one stay under the MIT licence they came with. The names and logos are trademarks (`TRADEMARKS.md`).

## 1.1.58

- **Credits and licences** (Settings → This box → About): every part on the card and every game the box can install,
  with what it does, who makes it, its licence and where its source is. OK on one shows its source as a code to open
  on your phone. The few parts that aren't free software say so: the Pi's start-up firmware, the Wi-Fi and Bluetooth
  firmware, Widevine (for the DRM apps), and AssaultCube's and Sauerbraten's maps, sounds and pictures.
  - It's drawn from one file, `home/credits.json`. The tests check it against every package install.sh puts on a box
    and every game on the list, so nothing new comes in without its licence and source.
- **Sofa Craft, powered by Luanti:** its tile and the credits say what it is (Luanti, with its Minetest Game).
- **AssaultCube and Sauerbraten are never on a card.** Their maps, sounds and pictures are free to play but not free
  software (not for commercial use), so a box installs them only when someone asks for them in Games. A test fails if
  the card's build ever installs them, and the build itself stops if one is on a card. Games no longer calls every
  game open source: those two say their data isn't free software.
- **Your TV's own tracking** (Settings → Help): many smart TVs work out what's on their screen, this box's picture too,
  and send it to their maker ("ACR"). Brand by brand (Samsung, LG, Vizio, Sony, TCL, Hisense, Roku TV, Google TV and
  Fire TV sets): where to turn it off, and the advertising settings next to it, from each maker's own help pages, with
  a code to open them on your phone. Menu names change between models and years, and the page says so.
- **Only what the box can prove:**
  - Sofa Shield keeps known ad and tracker sites out (not every ad: those from the same site as what you watch still
    show).
  - The secure phone remote: what you tap and type isn't kept (the service's log has only the time and address of
    each request).
  - Send a report leaves out what the box plays, cuts web addresses short, and blanks passwords and codes (it used to
    say "no titles", but an app's own error messages go as the app wrote them).
  - The guide and docs/privacy.md: the box keeps no usage statistics and tells no one what you watch but the Sofa you
    play it from; Live TV on a new box starts with Classic Cinema and only the channel lists you add.

## 1.1.57

- **Home answers the remote quicker on a Raspberry Pi 3.** In a test browser set up like a Pi 3's (its light look),
  the presses along Home's rows and down to the next now have the browser draw (raster) about a twelfth of what it
  did, and work out styles about a fifth as often. Effect by effect:
  - **The rows slide on the graphics chip.** A row gliding to the app in focus was drawn again for each step of the
    glide. Now each row is a layer of its own that the graphics chip slides, and a press no longer splits the row
    into new layers around the tile in focus (each drawn again from nothing, twice a press).
  - **App icons at the size Home draws them.** The box keeps each site's own icon, often 512 or 1024 pixels across,
    for a tile 150 pixels wide: the Pi decoded up to fifty times the pixels it showed, and again whenever it drew
    them. The box now makes a copy at the tile's size once (192 pixels; 384 on a 4K TV), and the browser keeps it.
  - **An icon's look is worked out once.** Whether an icon is white on clear (it gets the app's colour behind it)
    was found by reading the whole picture back each time Home showed it, often in the middle of a press, as icons
    arrived while a row scrolled. Now once per icon, when the box is quiet, and remembered.
  - **Nothing moves on a press in the light look.** An app's icon still lifts in the tile in focus, the tabs and
    switches still change, a sheet still opens: at once, instead of over a fifth of a second (each movement was a
    layer made for the moment and dropped after).
  - **The background that never showed isn't drawn** (every board, the same picture on the TV): the page's own
    background is drawn over it. It was a layer the size of the screen for nothing, and on the full look two glows
    moving for ever, a new frame 60 times a second while Home sat still.
  - **The clock** redraws when the minute changes (every 10 s before), and Settings' parts that refresh every 2.5 s
    are made only when they're on the screen, the phone's codes once.
- **Sofa's pages on a Pi 3** (with Sofa 1.5.3): the rows of posters slide the same way, and the banner's slow zoom no
  longer keeps the graphics chip busy for as long as Sofa's home is open.
- **A report says how quickly each page answers**, page by page: Home, Settings, the App Store, Sofa's own pages. For
  each, how many presses answered within 0.05, 0.1 and 0.25 s, the slowest, and for the slow ones where the time
  went: waiting for the page to be free, the page's own code for the key, or drawing the answer. It also says whether
  the browser draws with the Pi's graphics chip. The measure no longer disappears when Home loads again.

## 1.1.56

- **Raspberry Pi Imager's settings no longer stop the box.** A user name and password typed into Imager's OS
  customisation (Imager 1.8 and 1.9 offer it for a card picked with Use custom; Imager 2 doesn't) left the TV on the
  boot screen, or showing a login, instead of Sofa. Raspberry Pi OS makes that user with its own tools at the first
  start, and they end by setting the box to start into a text console and putting a login on the TV's screen, which
  stops Sofa there. Now the box puts both back as soon as they're done, at the first start and at every start after,
  and Sofa comes up on the TV: the setup, as on a card written with no settings.
  - Imager's other settings are kept: your Wi-Fi (the box joins it by itself, so the setup's first code is for your
    home network), SSH, the time zone, the keyboard and the box's name on the network.
  - Imager's name for the box rewrote the list of names Sofa Shield keeps out, and Shield was off without saying so.
    The box keeps a copy and puts it back.
  - The first start's own work from Imager's settings (fetching package lists) gets what the TV leaves of the
    processor.
  - Reset to how it came forgets the Wi-Fi Imager gave it too.
  - `sofa-box doctor` says if the box starts into anything but the TV's screen, and the card's report lists Raspberry Pi
    OS's first-start tools.
- **Home says when the box is short of power, or hot.** The Pi keeps a record of both, and the box only said so in its
  reports (and in a two-second message). Now Home has a calm note: "The box is short of power" (it can freeze or
  restart: use its official power supply, plugged into the wall, with a short cable) or "The box got hot and slowed
  itself down" (leave air around it). It shows once a start, until you leave Home, and never takes the remote's first
  press. **Settings → Help** says it all along, or that power and heat have been fine since the box started.
- **The right address under the setup's code.** Beside the code to scan, the TV said "or open <address> and type
  <code>". With the secure phone remote on (the default), that address was the Sofa Box service's, which won't take a
  typed code ("Away from home, scan the code on the TV"). Now it's the box's own address at home, and when the box
  doesn't know that one, the TV just asks you to scan.

## 1.1.55

- **Stable and testing.** A box now gets its updates from one of two channels (Settings → Software).
  **Stable**, the default: only a version that has been tried on a real box, the one named in
  `deploy/sofa-box/STABLE`. **Testing**: main's newest, as soon as it's merged, which is what every box got until
  now. A box on Stable is offered the stable version only, and only when it's newer than its own.
  - **Update the box installs exactly the version it offers.** Before, it ran main's installer, which took
    whatever was newest on main that minute. Now a box on Stable gets the files of the stable version's own
    release (its tag, `box-os-vX.Y.Z`), installed by that version's own installer; a box on Testing gets main's
    newest, as before. Neither ever goes back to an older version than it has.
  - Software says which version this box has (the stable one, or a testing one), and what each channel has on
    GitHub now.
  - No version is marked stable yet: until the owner marks one, a box on Stable is offered nothing.
  - A box older than 1.1.55 doesn't know the channels: its next update still takes main's newest, and from then on
    it follows Stable. A new box set up with the one-line install gets the stable version.
- **Update by itself every week** (Settings → Software; off unless you switch it on, and Stable only): once a week,
  at night (3 to 5 o'clock where the box is), with nothing playing and no game open, the box installs a new
  stable version if there is one. One that didn't take (no internet, say) is tried again the next night, three
  nights at most.
- **The releases page says which card is which.** The newest card (`sofa-box`, the same link as ever) is the
  **testing** card now. The **stable** card is at <https://github.com/krintoxi/sofa/releases/tag/sofa-box-stable>
  (its file always `sofa-box-stable.img.xz`), copied from the stable version's own release, which is titled
  "(stable)". Marking a version stable is a one-line change to `deploy/sofa-box/STABLE` (the guide's "Stable and
  testing"); only a numbered card can be stable.
- **The same system on a card from the same commit, any day.** Cards are built on one dated Raspberry Pi OS Lite
  image, pinned with its SHA-256 in `tools/sofa-box-base-image.txt` (2026-10-06, the one 1.1.54's card was built
  on), and the build stops if the download isn't that image. It used to take whatever Raspberry Pi OS was newest
  that day. The packages the installer adds still come from apt on the day, so each card's report now ends with
  every package on it and its exact version.
- **Cards are published one at a time, and never backwards.** Merges close together used to build at once and
  race over the newest card's files, and the last to finish won, even when it was older. Now they queue, in order,
  and a card replaces the testing card only if it's at least as new.

## 1.1.54

- **Big skips work in videos Sofa converts for the box** (HEVC on a Pi 3, or anything else the box can't play as it
  is). Such a video comes as a stream Sofa makes as you watch, from where you started, and the box's player could
  only go as far as Sofa had got: Page Up's 5 minutes, several quick presses of right, the number keys, the phone
  remote's line or Skip intro past that point, or going back before where it started, could stall or land somewhere
  else. Now the box has Sofa convert it again from where you're going, as Sofa's own web player does, and it plays
  on from there.
  - The line goes there at once. While Sofa gets it ready (a few seconds), the picture holds still and a note in the
    middle of the screen says so; play and pause meanwhile are for when it's there. If Sofa can't (busy converting
    for someone else), the TV says so and the video goes on where it was.
  - Skips into what Sofa has converted already go there at once, as before.
  - Your place is saved from the new place on, the phone remote's line shows it all along, and subtitles keep time.
  - The number keys go through the player screen now (1 is 10% in, 5 halfway, 0 the start), so they work in these
    videos too.
  - It takes Sofa 1.5.2 or newer (its page tells the box how it asked Sofa for the video); with an older Sofa, skips
    work as before.
- **No more waiting on mpv now and then.** Two questions to the box's player at the same moment (where it is, and a
  key or the phone remote) could leave one of them waiting two seconds for an answer that had already come.

## 1.1.53

- **One player for every video, made for the TV.** Sofa's films and episodes, Live TV, USB drives and discs all play
  in the box's own player (mpv) with a screen of its own in Sofa's look: the title and where it resumes from, then a
  panel with the time line, how long is left and when it ends, Skip intro, Live TV's channel banner, the options
  menu, the volume. Everything sits inside the part of the picture every TV shows (5% in from each edge), at 720p
  and 1080p alike.
  - **The "ugly player" was most likely mpv's own desktop controls.** They came up whenever the pointer moved over the video
    (the phone's touchpad, a stick, the box tidying the pointer away) and stayed, because the box parks the pointer
    in the bottom right corner: right on mpv's control bar, which hugs the bottom edge a TV crops. mpv's own text
    ("Resuming…", the volume, the banner) sat in the top left corner, also in the cropped part. Now mpv has no
    pointer at all and draws only the box's screen.
  - **The phone remote works the same player the same way.** Its OK, arrows and play/pause are the player screen's
    keys, as on the TV's remote; up and down show where you are (on Live TV they change the channel: before, they
    went to the page behind the video), and its keys work the options menu while it's open.
  - **The other player was the page's.** When mpv couldn't start a video, Sofa played it in the page instead (and that
    title in the page from then on): a desktop player whose buttons sit 20 pixels from the screen's edges, played
    by the browser instead of the box's player. On the box it now says what went wrong, on the same card, instead.
- **Resume starts where you left off.** A video Sofa converts for the box (HEVC on a Pi 3) started up to half a minute
  late: mpv took Sofa's playlist, still being written, for live TV and began three segments from its end, ignoring
  Sofa's "start at the beginning", and the place it then saved was off by as much. It starts at its first segment
  now. Resuming any video also starts at once at the nearest frame mpv can show, instead of decoding seconds of video
  first to be exact.
- **No other screen before the picture.** The moment you press Play or Resume, the TV shows the player's start card
  (the page draws it, mpv's own takes over in the same place); before, the page sat unchanged until mpv appeared.
  **Resume on Home** plays straight away with Sofa 1.5.1 (it used to open the title's page and wait for a second
  press), and Back from it goes back to Home.
- **Quicker.** OK, the arrows and Back are answered inside the player (each used to start a program that asked the
  box, which then asked mpv): pausing took 28 ms and takes 1.5 ms on a fast computer, more on a Pi. Skipping several
  times quickly is one jump, not a queue of them. The first video after a start no longer waits for mpv to be asked
  what it can do (done when the box starts). On a Pi 3, Sofa's pages no longer play trailers and previews in the
  browser while you browse (Look and feel can turn them back on): in a scripted minute of browsing, the browser
  played 10 videos and used 16.8 s of processor time before, none and 4.5 s now (on a fast computer, without its
  video hardware). Starting a video no longer freezes the page while it asks the box.
- mpv's messages lose any web address before they reach the screen, the box's log or a report (an address names the
  title), and the player screen's file saying what's playing is deleted when it stops. The box answers a key's request properly when it comes with a body, so the next request on that
  connection isn't lost.

## 1.1.52

- **Sofa Craft with a controller.** The right stick turns the camera now. Sofa Craft (Luanti, an X program) hides the
  pointer and puts it back in the middle of the screen every frame, turning by how far it had gone; the box's
  screen can't put an X program's pointer anywhere, so the camera stopped at the edge of the TV. The stick now holds
  a pointer of its own off the middle by how far it's pushed, and back in the middle in turn: Sofa Craft reads a
  turn each time. In its menus (the inventory, a chest: the pointer showing) the stick moves the pointer as before.
  B sneaks (held) instead of opening the menu; Start opens the menu. Games says which button does what.
- **Leaving a game or an app no longer ends on a white screen.** Home, brought back after a game (or from an app),
  is checked a moment later: if it shows nothing it loads again, and if it doesn't answer at all a new Home takes
  its place.

## 1.1.51

- **The setup carries on after a restart.** On a Pi 3, joining the home Wi-Fi at the setup could restart the box,
  and the setup then began again from its first screen. Raspberry Pi OS restarts a Pi whose system stops answering
  for a minute (its watchdog), and at that moment the setup was making the Wi-Fi chip do everything at once: it
  switched from the box's own Wi-Fi to the home one while Bluetooth looked for remotes non-stop on the same chip. Now
  Bluetooth rests while the box joins. If the box restarts anyway, it waits for the home Wi-Fi it was given (it made
  its own again after 15 seconds, before a Pi 3 had joined, which took the chip off the home Wi-Fi), remembers that
  it joined, and the TV goes on at the last step, keeping the phone as the remote. The phone's link to carry on with
  still works after the restart, and the phone waits for the box for up to seven minutes.
- **The Setup Assistant opens on the phone.** The box's own Wi-Fi had the same name every time a box was set up
  (from its Wi-Fi chip), so a phone used for an earlier setup remembered it, and its sign-in sheet didn't open by
  itself. Each card now names it afresh. Its sign-in page is up before a phone can join, and the Wi-Fi has no IPv6.
  When a phone has joined, the TV shows the code to scan at once instead of waiting for a sheet that might not come.
- **The setup opens by itself on a new box,** even when the box's helper is slow to answer at the first start.
- **After the setup, Home.** Finishing landed on Home with Open Sofa in focus, so the OK pressed again while the apps
  went on opened Sofa, and "Where's your Sofa?". OK rests for two seconds after Finish. "Where's your Sofa?" comes up
  only when Sofa itself is opened; Live TV, on Home, never asks: it plays from the Sofa that opens, else the last one,
  else Sofa on the box.
- **"Where's your Sofa?" says which Sofa is which.** Each one found at home shows its computer's name and kind (from
  what it announces on the network: "Living Room iMac"), how many films and shows it has, and its address in small
  type; the same Sofa found at two addresses is one entry, and the one Sofa last opened is marked. At its foot:
  ask each time Sofa opens, or go straight in (also in Settings → Sofa).
- **Typing the Wi-Fi password on the TV.** A bigger field you can read from the sofa, with the letters showing (Hide
  hides them) and how many there are; even rows of bigger keys; Join at the end of the keyboard's last row, a press
  or two from any key. Back closes it (at the setup, Back did nothing there).
- **A new phone remote.** A bigger pad that lights the edge you press, labelled Back, Home and Menu just under it,
  the player's and the volume's buttons in two bars, a tab bar that stays put. The Setup Assistant shows its steps as
  a bar, Wi-Fi networks with their signal, and the password under the one you picked, with Show.
- **The remote answers quicker.** Buttons press when they're touched, not when the finger lifts (a tap's tenth of a
  second or so); a shorter swipe is a step; a held arrow repeats sooner and faster. On the box, each press is
  answered at once and done in order (measured here: the phone's answer 21 ms before, 1 ms now, with the browser
  taking 8 ms a call), the browser gets the key without waiting for a round trip first, answers go out in one
  packet (Nagle's algorithm held a second one until the phone acknowledged the first, up to 200 ms on a phone), and
  through the relay presses are done on the box itself, with two requests always waiting at the service.

## 1.1.50

- **Cosmic Cascade, a whole puzzle game.** Gems fall one at a time; three or more of a colour in any line clear (a
  wild gem stands in for any), and chains follow. Endless, faster with each level; sixty puzzle boards in six
  chapters, each made to be solvable with the gems it gives (with a hint that works out a way from where you are);
  versus, two players or against the computer at three levels, where big clears and chains send stones across and
  a long round ends with the sky falling; and a board of the day. Hold a gem for later; a full star meter fires a
  beam down a column. Best score, highest level, longest chain, puzzles solved, the day's board and wins against
  the computer are kept on the box (the old "HI" label is gone). It's on the box's 2D engine now, and holds 60
  frames a second at a Pi 3's pace.
- **Void Drifter:** darts dive at you instead of circling for ever just out of reach (a fight could never end), and
  missiles are quick enough to catch them.

## 1.1.49

- **Void Drifter, a whole space run.** Four zones (the Outer Belt, the Hive Reaches, the Glass Nebula, the Deep), each
  a map of sectors where you choose the route: fights in waves, asteroid fields to mine, events with choices (a
  distress call that may be a trap, a derelict to strip, a trader drone, an ion storm, a smuggler's cache) and shops,
  then a boss: the Maw lunges and spits rock, the Hive Carrier sends its swarm, the Prism sweeps beams and fires
  rings, the Dreadnought broadsides, fires missiles and charges a beam across the sector. Six weapons, levelled up
  at shops; eight modules (shield, magnet, drone, armour, thrusters, salvager, nanites, overclock). Five kinds of
  foe. Ships unlocked between runs: the Wasp, the Bulwark and the Spectre. Fly with one stick and aim with the
  other, or let A aim at what's nearest. Two ships together; a downed one comes back when the other flies close.
  Your best score and furthest zone are kept on the box. It's on the box's 2D engine now.

## 1.1.48

- **Rune Tactics, a whole tactics game.** A campaign of fifteen battles on a map whose roads branch: meadows,
  marshes, ashlands, frostfell, ruins and a crypt, three of them bosses (the Bog King pulls heroes in with his
  tongue, the Emberwyrm breathes a row of fire, the Hollow Crown raises its dead and slips away when crowded), and
  two to hold for a set number of rounds. Five heroes who level up and learn spells: Kael (shield bash, guard,
  cleave), Lyra (pin shot, volley), Orin (firebolt, flame wall, meteor), Sefa (mend, bless, revive) and Vesk
  (frost, gust, chain lightning). High ground, cover, fire that spreads, water to freeze, pits to shove foes into.
  Ten kinds of foe, each with a trick: goblins, bone archers, brutes that shove, shamans that heal, wolves that
  flank, slimes that split, fire imps, golems that can't be moved, wraiths that drain, bombers that go off. The
  campaign is saved between battles; skirmishes on fields made up each time; two players taking turns. It's on
  the box's 2D engine now.

## 1.1.47

- **Shadow Heist, a whole stealth game.** Twelve heists in three buildings: Ashcombe Manor (carpets, libraries,
  a jewelled egg), the Coppergate Bank (marble, cameras, the gold vault) and Halcyon Tower (metal floors, server
  racks, the chairman's safe), each laid out from its own seed and harder than the last. Light worked out a tile
  at a time round the walls: switch a room's lamps off to hide in it, until a guard notices and puts them back on.
  Noise from your pace and the floor you're on. Guards with torches who hear and come to look, search, chase,
  radio each other and call for help; cameras that sweep. Smoke, a noise-maker, lock picks and a jammer. Stars for
  the loot you take, ranks for never being seen and never raising the alarm, records kept on the box. Two thieves
  together: a second controller joins on the heist screen or mid-heist, and frees a caught partner. It's on the
  box's 2D engine now.

## 1.1.46

- **Micro Drifters, a whole racing game.** Twelve tracks in four settings, each with its own weather: Harbour Loop,
  Market Run (rain) and Skyline Sprint (a figure of eight over a bridge at sundown) in the city; Dune Rally, Canyon
  Jump (a sandstorm, and a gap to clear) and Mesa Mirage in the desert; Pine Ridge, Frozen Lake (across the ice) and
  Avalanche Pass (switchbacks in a blizzard) in the snow; Neon Strip, Dockside (a storm, and a canal to jump) and
  Midnight Express (fog, over the overpass) at night, with headlights, street lamps and neon. Skid marks and tyre
  ruts stay for the race; cones, drums and snowmen get knocked flying. Four cars that drive differently (Pip,
  Brute, Scout, and Bolt, unlocked by winning a cup); drifts that charge a boost; rocket starts; jumps, ice, oil,
  puddles, mud and boost pads. One to four players on one screen with bots filling a field of six: a championship
  of four cups and a fifth for champions, at Club, Pro or Legend; quick races; time trials against the ghost of your
  best lap; Knockout. Best laps, best races, medals and the longest drift are kept on the box. It's on the box's 2D
  engine now: the cars are drawn a pixel at a time at every angle, and the tracks are painted as they load.

## 1.1.45

- **Neon Brawler, a whole beat 'em up.** Five stages through a city at night: Rain Street, the Neon Market, the Night
  Train, the Foundry Docks and Skyline Tower, each with its own look (rain, lanterns, the city rushing past the
  train's windows, containers under work lamps, a roof under the great neon sign). Three fighters to choose from:
  Vex (even all round, a four-hit chain ending in a roundhouse), Brick (slow and heavy, throws harder, slams the
  ground) and Juno (quick, a five-hit chain and a spinning kick). Eight kinds of foe (punks, knife-wielding slicers,
  bruisers who grab, runners who charge, tossers who throw bottles, riot police behind shields, flying drones,
  wreckers with sledgehammers) and four bosses: Diesel, Razor, Hammerhead and Vox, each with moves of their own and
  angrier below half. Chains that end in a launch, juggles, grabs with knees and throws, pipes, bats and bottles,
  a special meter (or a special that costs a little health when it isn't full), hit-stop and shake. Two players
  together: a second controller joins at any time with Start. Your best score, best combo and the furthest stage
  are kept on the box. It's on the box's 2D engine now: the fighters are drawn from their bones a pose at a time.
- **The 2D engine's light** can be cleared each frame (`Light.begin(fill, true)`), so a see-through dark stays as dark
  as it's asked for.

## 1.1.44

- **Tidewing 2.** Six new waters, twelve in all: Stormwall (a gale under the cliffs, with rain, lightning and a
  big swell), Glasswater Lagoon (a reef-ringed lagoon at night where the water glows), Floe Run (ice cliffs, floes
  and snow), Riverrun Gorge (up a river between red-rock walls), Ember Atoll (round a smoking volcano, ash on the
  wind) and Drowned Arcades (a sunken city's arches in clear shallows). Three cups of four races with points for
  every place: a trophy opens the next cup and wins a skimmer. Four skimmers that handle differently (the even
  Wren, the quick-turning Swift, the fast Gannet, the heavy Albatross). Time trials against the ghost of your best
  lap, kept on the box. Ride close behind another for its slipstream, and jump the crests of the swell: both fill
  your boost. With two controllers, two players race on one screen, a view each, with the three rivals.
- **The box's game engine** has ground with height for its 3D worlds (`Land`: drawn by the GPU, or painted and
  stood up on the 2D sea) and draws a split screen in 3D and on the 2D sea.

## 1.1.43

- **Cinder Knight, a whole adventure.** Four regions of four stages: the Sootwood, the Sunken Kilns, the Glasswater
  Deep and the Hearthspire, each ending in a boss (Old Charhorn, Brickmaw, the Shard Wyrm and the Snuffer). A boss's
  bar shows only once you're in its room, and its gates shut behind you until it falls.
  - Braziers to rise at, three ember shards hidden in every stage (behind cracked walls, up high, behind frost
    veils), and a forge on the Ember Road to spend them on: blade, heart, glow and draughts.
  - Moves learned as you go: the second leap (from a shrine in 1-2), then the cinder dash, the wall climb and the
    ember shield, one from each boss. Each is needed in the next region, and some shards wait until you can come
    back for them.
  - Eight kinds of foe: cinderlings, ashbats, husks with spears, kiln grubs, spouters, shardbacks (their crystal
    front turns your blade), glass wisps and snuff shades.
  - Dark but readable: torches, braziers and the knight's own glow light the way, in colour; layered backgrounds;
    a world map, three journeys kept on the box, your best times, and its own music. Every stage can be finished
    with the moves you have by then (a test plays them all).
  - `#demo` has it play itself (for the games check), keeping nothing.
- **The box's 2D engine (Low2D, `games/low2d.js`).** Built on the box's game engine, for the box's games in pixels:
  a crisp picture fitted to the TV, a fixed-step loop, tiles drawn once and copied after, layered backgrounds,
  particles, light and shadow with coloured glows, screen shake and hit-stop, a pixel font, and the title, pause,
  options and saves in one look, controller first. Cinder Knight is the first game on it; the box's other small
  page games move onto it as each is made better.
  - Three looks (light, full, rich), each at 60 frames a second or a steady 30. The box picks (a Pi 3 starts light)
    and a governor keeps it steady, stepping down before a stutter shows. A steady 30 is better than an uneven 60,
    so a box that can't hold 60 keeps the full look at a steady 30, and nothing goes below 30.
  - Options in every game on it: **Look** and **Frames**, "for this box" or held, the same in the box's browser,
    in Sofa or on a website. The box's test runs once for all the games on it.
  - Depth (a block's side receding into the screen), a layer in front of the camera, reflections in still water,
    and the camera's moments (it leans in when a boss enters, and tilts with a hard blow).
- **For the games' makers:** `games/ENGINE.md` has a section on Low2D; `#tier=light|full|rich` and `#pace=60|30`
  hold a look and a pace for checks.

## 1.1.42

- **Gloamwell for two.** A second controller joins at any time: Start on it (or A when the screen asks). Its player
  brings one of the three Wickbearers or makes a new one, and plays beside the first on the same screen, with their
  own gear, loot (marked in their colour), XP, belt, skills, familiar and half of the HUD, and their own menus (one
  at a time in the village). Kills and the notice board's tasks count for both. The camera keeps both in view and
  neither can walk off the screen. A fallen Wickbearer comes back when the other holds A beside them; if both fall,
  the descent ends. The foes are tougher for two. Either can leave from their pause menu (when the first leaves, the
  second plays on as the first), and both are kept. The keyboard is the first player's.
  - Each controller is read on its own. The box's echo of a press (the keys it makes for its own menus) is dropped
    only when that same button was just pressed, so a keyboard's keys still count while someone else plays.
- **Gloamwell's guardians, reworked.** Each has a room of its own, an entrance (A or Start cuts it short), and a
  last stand below a quarter of its HP, with a move kept for the end:
  - Old Mire rises out of the mire. The cistern's roof drips mud where a mark shows first; at the last it
    belly-flops twice, a wave from each landing.
  - Mother Tallow rises out of her own wax as four great candles catch, one by one. The candles weep lines of hot
    wax; at the last she melts, burning where she walks, and the candles spit fire.
  - The Moth Regent comes down through a column of dust. Moths drift round the room, stinging and dimming your lamp;
    at the last there are more of them, and an eclipse covers two dives.
  - Sister Knell tolls three times, nearer each time, and is there. Old bells fall from the belfry's roof; at the
    last her bell cracks (a second, slower wave) and she sings a requiem: three blinks, a ring of orbs from each.
  - The Kilnfather comes down among vents that wake one after another. They erupt in turn; at the last two at a
    time, his slam sends fire out along eight lines, and he melts down in three rings of fire.
  - The Gloamheart beats three times, its veins answering, before its eye opens. The veins pulse with its beat, one
    set and then the other, so there's always a way through; at the last, a nova of three waves.
  - The whole room is in view once its guardian wakes, the guardian carries a light of its own, and its bar marks
    a half and a quarter. Saves are as before.
- **Gloamwell is smoother on a Pi 3.** A frame takes about half the work it did: words and the HUD are drawn once
  and copied, the floor's still lights and its shadows are made ready ahead, and the floor's pictures are copied
  whole. The effects setting (Auto) steps down within a second or two when frames come late, and on its lightest
  step draws the dark at a quarter of the screen's size and leaves out the crowd's shadows. With each frame made to
  take 20 times as long (about a Pi 3), a big fight with every effect takes 13 ms a frame and runs at 59 frames a
  second (it took 20 to 26 ms, at 38 to 49 frames a second); on the lightest step, 11 ms (it took 18). Two players
  in a big fight, and the guardians' last stands, run at 59 too. A real Pi 3 is still to check.
- **`#demo` has Gloamwell play itself**, for the games check: a Wickbearer who can't fall, fighting on the sixth
  floor. It keeps nothing.
- **`#slow=N` makes each of Gloamwell's frames take N times as long**, as on a processor N times slower, so a fast
  computer can stand in for a Pi. Chrome's own slowdown is no good for this: it stretches short frames only a few
  times over (about 3× when it says 10×).

## 1.1.41

- **Ironmaw's arena.** Six arenas of its own: the Crucible round a lava pit, the Coldyard under falling snow, the
  Catwalks over a smelter (steam pads throw you up to the walkways), Rivet Row's tight halls, the flooded Pumpworks,
  and Kiln Ring, two bases across a lava moat. Four ways to play: everyone for themselves, two crews (Ember and
  Frost), holding the ring, and the Last Shift, everyone together against the foundry's waves. Up to seven bots of
  five skills, each with a way of fighting and weapons it likes: they find their way round the fire, go for what
  they need, dodge, and lead their shots. Up to four players share the screen, each with a controller and a view
  of their own, and anyone joins from the arena screen with a press. Streaks are called out, every match ends with
  a table, and the box keeps your best on each arena. A Pi 3 plays up to five bots and two players.
- **The box's game engine** draws split screens (a picture a view, each with a helper where there are cores to
  spare), swaps a sprite's colours for a crew, and finds ways round fire.

## 1.1.40

- **Ironmaw 2: the Ice.** A second episode under the foundry: Cryo Labs, the Glacier Mine, the Drowned Pumpworks
  (wading slows you), the Reactor (take its key and the alarms start), and the Frost Engine, where the Coldheart
  waits: its core shields it until it opens to fire, and below half it calls its drones and the vents breathe
  frost. Four new enemies (drones that fly, bulwarks whose plates turn shots from the front, sappers that lob
  bombs, and the Coldheart) and two new weapons (the Nailstorm, six barrels that wind up, and the Frost lance, a
  beam of cold through everything in its way). The four foundry levels get windows, vents and flickering lamps.
- **More to see, and to hear, in Ironmaw.** Light has colour (warm by the lava, cold in the Ice, green in the
  reactor, red when the alarm sounds), walls and floors keep rivet holes, scorch, blood and frost, grates, bars,
  railings, windows and fences are see-through, steam vents breathe, lamps flicker and spark, snow falls in the
  yards. Enemies walk in four steps, show their attacks coming with a glow, and break into glowing slag in a big
  blast; spent rivets and shells bounce; the view dips when you land and shakes with a blast (Options: Screen
  shake); footsteps sound like the floor; every sound comes from where it happens. Specks right at the eye no
  longer fill the screen.
- **The box's game engine draws on every core.** On a Pi (four cores), two helpers draw strips of Ironmaw's
  picture at the same time as the page runs the game (Options: Drawing, to keep it on one). The page stays at a
  steady 60 a second while they draw. `#demo` has Ironmaw play itself (for the games check), and `#slow=N` is
  for checks: Chrome's own slowdown stretches a frame's work only about 3× when it says 10×.

## 1.1.39

- **The box's own games can tell controllers apart.** Each controller is a player, numbered as it connects (when
  several turn up at once, the one pressed first is player 1), and a game can let someone join at any time. A
  player whose controller goes away keeps the place for when it comes back.
  - Games for one player follow whichever controller was used last, so any controller works them; before, most of
    them heard only the first one.
  - Holding a direction on the D-pad for more than two and a half seconds let the box's own repeated arrow keys
    through as well, so a list could move two places at a time. A held direction now counts as the controller in
    use.
- **A games check, to measure the box.** The graphics check (`127.0.0.1:8091/box/games/probe/` in the box's
  browser) has a Games check: it plays each of the box's own games for 15 seconds in turn and shows on the TV how
  each one ran: frames a second, late frames (more than 25 ms apart), the slowest frame, the game's own work each
  frame, memory, and the rung the game chose. A starts it, B stops it or goes back. On a Pi 3 it is the measure of
  each game.
  - Games can play by themselves for it (`#demo` in their address): Tidewing (riding behind a rival), Cosmic
    Cascade, Micro Drifters and Shadow Heist do now. The others are measured on their title screen, and the table
    says which. A game playing by itself takes no controller and saves nothing.
  - Memory: the box's free memory while each game runs (`/box/api/info` gives it now, `memory_free`), and the
    page's script memory where the browser gives that exactly (Chromium can round it and refresh it only every
    20 minutes; the check notices and says so).
- **For the games' makers:** `pad.js` has `SofaPad.players()`, `SofaPad.player(n)` and the `joined` and `left`
  events; Low3D's `Input` says who pressed and has `input.player(n)`; Low3D games report their rung to the check
  (`window.SofaStats`). `games/ENGINE.md` says how.

## 1.1.38

- **A new box comes with no channel lists.**
  - The box's own Sofa used to add two community channel lists, English and Spanish, by itself.
  - Now Live TV starts with Classic Cinema, and you add the lists you want from Live TV, one press each.
  - Boxes set up before keep their lists.
- **The guide no longer suggests a user name in Raspberry Pi Imager.** Setting one there stops the box's own screen
  from starting. Step 3 now says to leave it unticked; a fix is on the way.
- **With Sofa 1.5.0:**
  - Retro TV's decades are off until someone turns them on in the box's Sofa (Server → Live TV).
  - Away from home, Live TV plays only straight from where each channel is streamed.

## 1.1.37

- **No black arrow in the middle of the screen at the start.** As soon as anything on the box can point (the phone
  remote's touchpad, a controller's stick), the screen's shell draws its own black arrow mid-screen. Nothing hid it
  until the pointer first moved, which usually meant until a controller was used. Now Home, once it's on the screen,
  has the box put the pointer in its corner, which hands it to the page, and the page hides it. Pages also ignore
  that move, so the box's own pointer doesn't flash up for it.

## 1.1.36

- **Settings, as on a TV.** What there is to set is a list down the left, and the one you're on shows beside it:
  Wi-Fi and network, Remotes and Bluetooth, Sofa, Picture and sound, Home screen, Sofa Shield, This box, Software,
  Help.
  - It used to be one page of 13 cards, over 5,000 pixels tall. Only the part on screen is drawn now (78 elements
    instead of 259), so a Pi 3 answers the remote quickly there.
  - New data redraws only that part, not the whole page 4 or 5 times as it opened.
  - Back comes out to the list, and Left from a part goes to its place in the list.
- **Settings didn't open sometimes** ("Cannot read properties of undefined (reading 'on')" in a report). It was drawn
  between its two answers from the box, before the Sofa Shield one.
- **A keyboard on the TV.** OK on any field (the box's name, a town for the weather, an address, a Wi-Fi password)
  opens a keyboard you type on with the remote or a controller, with capitals, numbers and symbols. A real keyboard
  types into it too.
- **Wi-Fi.** One list, in Settings and at setup: signal bars, a lock, and the one it's on marked. Picking one opens
  its password on the TV's keyboard (Show to see it), and how the joining goes shows right there: "Joining…", then
  connected, or "The password isn't right" with the password kept to fix. Settings used to say "The TV shows how it
  goes", and then didn't show it.
- **Setup's first screen** puts the phone first and biggest (the easiest way), with the remote and a keyboard beside
  it and drawn icons instead of emoji. The Internet step no longer says "Looking for Wi-Fi…" for ever when there's
  none to find.
- **Reports tell heat from power.** A Pi that slowed down because it got hot (`0x80000`) was reported as short of
  power, with advice about the power supply. Now it says it got hot and to give it air. Short of power still says to
  use the official supply.
- **Each page opens at its top** (the browser kept the old place after a restart of the home screen).
- **Sofa 1.4.5:** Sofa's menu down the left glides open over the page and dims it, goes to the page you're on, and
  goes back to where you were.

## 1.1.35

- **Sofa 1.4.3.** On the TV, a link to another site (the EdgeVenture.uk credit, GitHub) shows a QR code to open it
  on your phone, instead of leaving Sofa for a page with no way back but Home. Live TV channels that ffmpeg plays
  can't be steered into the home network.

## 1.1.34

- **Gloamwell: gems, familiars, hidden vaults and omens.**
  - **Gems.** Rubies, sapphires, emeralds, topazes and amethysts, each chipped, clear or radiant, turn up as you
    mine (with a chime and a burst of their colour) and on the deep's stronger creatures. Gear now comes with
    sockets (finer gear with more), and Vesk's forge has a third page, GEMS: set a gem, take one out, punch a
    new socket, or fuse three of a grade into one of the next (Crafting XP). A gem does one thing in a weapon
    (a ruby: more damage; a sapphire: a chance to chill; an emerald: to poison), another in armour or a helm,
    and a third in a charm or a ring. Sockets show as coloured dots on the gear, and gems in gear you sell or
    break down come back to your pouch.
  - **Familiars**, a new page among your character's (FAMILIARS): a cellar rat that fetches gold and tonics and
    digs up more (Ysolde, for hunt marks), a lantern moth that lights your way and gathers gold (caged in a
    hidden vault), and, from fallen champions, an emberwisp that spits fire at your foes and a mire toadling
    that lobs poison.
  - **Hidden vaults.** Now and then a cracked wall over a room hides a small vault: dust drifts from the
    crack, a draught gives it away, and a blow breaks it open on a chest, gold, and sometimes gems or the moth.
  - **Omens.** From the third floor down a floor can have one, told as you arrive: the dark runs deep (less
    light, more XP), a blood moon (a red dark, harder foes, more elites and gold), the swarm (many more, weaker
    foes), a gilded floor (a gilded thief runs from you spilling coins; catch it before it slips away and its
    sack bursts), and the restless dead (what you kill may rise again).
- **Gloamwell's engine.**
  - **The camera** trails you a little and looks ahead where you're going, instead of being nailed to you.
  - **An effects governor:** the game watches its own frames, and on a box that can't keep up it sheds the
    extras step by step (motes, then the coloured glows, then some particles), never climbing back to a step
    that ran late twice, and remembering where it settled. Options has VISUAL EFFECTS: AUTO, FULL or LIGHT. `#fps`
    in the address shows the step.
  - **Sound from where it happens:** a creature's sounds come from its side of the screen, quieter far off,
    and the well echoes: long in the cistern and the belfry, short in the tight halls, none in the village.
  - **Light that flares:** blasts, critical hits, levels, legends and vaults throw a moment of light into the dark.
  - **Between floors** the dark closes in on you, and opens again on the new floor.
  - As before: all of it is drawn and made in the page, offline. 60 frames a second with the processor slowed
    ten times; slowed thirty times, it drops one step and holds 55 to 61.

## 1.1.33

- **Edge Music opens as a TV app.** The box now opens it at `https://music.edgeventure.uk/?client=sofabox`, and
  Edge Music answers with its TV layout: straight to the player, remote-sized buttons with a clear focus ring, the
  arrows moving between them, and the remote's Back closing the full player, a menu or a dialog before it leaves
  the page. Things that need a phone or a computer (saving songs to the device, files from "this device", app
  installs, Creator Studio) are left out on the TV. A box that installed Edge Music before gets the new address by
  itself; nothing else on it changes.

## 1.1.32

- **The controllers' service rests when nothing is held.** It woke 33 times a second whenever a controller was on,
  even untouched; now twice, and right when a held arrow repeats (a stick that's a game's mouse still moves it
  smoothly). It also opened every keyboard, the TV's remote over HDMI and the box's own devices again every three
  seconds, to see whether they were controllers; now once, and again only when one changes.
- **Sofa 1.4.2**: Live TV's era tabs work again (choosing an era did nothing), the era you open is fetched first,
  a quicker guide, and updates a power cut can't break ([Sofa's changes](../../CHANGES.md)).

## 1.1.31

- **Gloamwell goes deeper.**
  - **XP you can see.** Every gain rises at the side of the screen with its skill's picture (Woodcutting,
    Mining, Crafting, Hunting, and the fight's own), and the skill you're training stays in view with how far
    it is to the next level. A new level brings fireworks, a pillar of light, and what it lets you do now ("YOU
    CAN CUT PALEROOT NOW"). Each stroke throws chips and sparks, what you take pops up, a clean stroke doubles
    it ("PERFECT!"), and now and then there's a bird's nest in the roots or a geode in the vein.
  - **Legends**, a sixth kind of gear, pink: eight things of old Wickhollow with powers you can see.
    Embertongue sets foes alight, the Quiet Bell tolls every fourth blow and stuns all around, Stormwick's
    blows leap as lightning, Mother's Needle looses ghost moths, Graveweave's bones take a heavy blow for you,
    the Crown of the Drowned chills what strikes you, the Heartseeker Band heals every eighth kill, and the
    Last Lamp reaches further and makes foes in its light smoulder. Guardians and champions carry them most
    often; a legend on the floor shows as a tall pink beam.
  - **New creatures:** the lampwraith, which drinks your lamp's light as it comes; the hookfiend, which throws
    a hook along a line it shows you and hauls you in (roll to slip it); the spore mother and her pods; and,
    in the Gloam Heart, a mirror shade of you that rolls and strikes as you do.
  - **Elites' powers:** frostbound (its blows slow you), bloodthirsty (it heals as it hurts you), stormcalled
    (lightning falls where it points), and warded (a ward to break first, which comes back). Deeper down, an
    elite can have two.
  - **Champions:** now and then a floor holds one, named ("Grisk the Gnawer"), twice the size, with two
    powers, its own bar at the top, and a champion's spoils.
  - **The fight, felt:** a swing leaves a fading crescent in the weapon's colours, blows land with a star of
    light, numbers spring up (critical hits large), creatures break apart into their own pixels, kills in
    quick succession make a streak worth XP at its end, the screen's edges redden when you're low, and each
    place below has its own dust, wax flakes, spores or motes on the air.
  - As before: all of it is drawn and made in the page, offline, and it stays smooth on a Pi 3.

## 1.1.30

- **Setup's end is calm.** The boot screen's rebuild (a minute of a Pi 3's whole processor) started within five
  seconds of pressing Finish, just as Home, the apps and Sofa loaded: the box's busiest moment, and the one when a
  box was seen to restart by itself. Now it waits three minutes after the setup (or after the box starts), until
  nothing plays and the processor isn't busy, and runs as a service of its own at the lowest priority, on one
  core, instead of inside the box's player service.
- **No web page can work the box.** The box's own controls (factory reset, restart, update, forget the phones,
  pair Bluetooth, go Home, the player's keys) answered a plain GET, so any site the box's browser opened (an app
  from the store) could set them off with a picture pointed at them. Now they take only a POST from the box's own
  pages; a GET only reads.
- **The phone remote's four digits can't be worked through.** After ten wrong codes typed in ten minutes, typed
  codes rest for ten minutes and the code changes; the QR code on the TV (now always its long link) keeps
  working. Connections to the phone remote that send nothing close after two minutes.
- **Reports arrive from a box that isn't registered yet.** A box whose id the Sofa Box service hadn't taken (it
  was offline at first, or the service said no) sent its report with that id, and the service answered "Unknown
  box". It sends it without the id now.
- **No limit on new boxes from one home.** The Sofa Box service took ten new boxes a day from one home, so a card
  flashed after that had no remote from away and no reports. It takes them all now (and a box asking again with
  its own id gets the same one back). The service on the iMac needs the new `sofa-box-certs.py` for this.
- **Sofa 1.4.1**: Retro TV favourites are kept, the guide's Right key stays in its row, and more (Sofa's
  CHANGES.md).

## 1.1.29

- **The setup is kept, whatever happens.** A box that restarted by itself a few seconds after its setup was
  finished could ask for the whole setup again: its settings were saved, but not yet on the card. Now
  settings, Home's apps, the Sofa servers, the phones that are remotes and the box's id are on the card before
  the box goes on. And a setup that's interrupted carries on at the step it was at, not from the start.
- **The boot screen is made once, gently.** Choosing a theme and a name rebuilds the Pi's start-up files (a
  minute of the whole processor on a Pi 3, at the end of the setup, when the box was busiest). Now it waits
  until the setup is done and nothing plays, does it once for both, at the lowest priority, and writes it out
  to the card before it's finished.
- **The setup's codes, polished.** When your phone joins the box's own Wi-Fi, it opens the Setup Assistant by
  itself (a sheet pops up), so the TV no longer flashes the second code (a plain http:// address, which an
  iPhone's camera may not open): it says the Setup Assistant is opening, and shows the code only if it doesn't
  (or when asked). In that sheet, the Setup Assistant says what's next: the sheet closes by itself when the box
  joins your Wi-Fi, then the camera and the TV's last code.
- **After the box joins your Wi-Fi,** the last code is the secure one only: the TV waits for it (up to five
  minutes, saying so when it takes long) instead of showing a plain address first, and the box looks for it
  every five seconds instead of thirty. The phone that carried on by itself has a link of its own, so scanning
  the TV's code at the same moment no longer uses it up.
- **Live TV by era** (Sofa 1.4.0): Live now, 2009–2012, the 2000s, 90s, 80s, 70s, 60s, 50s and Classic Cinema,
  with 17 more channels and programmes by their own names.

## 1.1.28

- **Tidewing, a 3D game made for the box.** Race a skimmer, a small hover-craft with a wing, low over open water
  through the gates of six courses, three laps against three rivals. Carve through the turns to fill your boost,
  pick up sparks, hit the boost pads, keep off the rocks. Low-poly islands and craft, a sea that moves on a Pi 4 or
  5, music made as it plays. It's in Games, with the controller from the start (A B X Y, or ✕ ○ □ △), and keeps
  your best times on the box.
- **Ironmaw, an old-style shooter made for the box.** The Ironmaw foundry under the ice has gone quiet, and its
  furnaces are still burning. Fight through four levels of rooms and corridors, keys and doors, lifts, lava and
  secrets, with five weapons against five kinds of enemy, the Furnace Warden at the end. It's made for the
  controller: the left stick moves, the right stick turns and looks, RT fires, LT aims, LB and RB change weapon,
  A opens doors, B turns you round, Y shows the map. A little aim help is there (Options can take it off), and the
  controller rumbles. It's drawn a pixel at a time, so a Pi 3 plays it whether or not it has a GPU; a Pi 4 or 5
  draws it sharper, with a glow round fire and lights.
- **The box's own games have a game engine.** Low3D (`games/low3d.js`) finds out what the box's browser can draw,
  tests it once (about two seconds), and starts at a size and distance the box holds steady. While you play it
  keeps the frame rate steady: a smaller picture, or 30 frames a second, when it must, and a sharper one when
  there's room. On a box without a real GPU (or one Chromium won't use) it draws the same world in 2D. It can also
  draw a world a pixel at a time, as Ironmaw does: rooms and corridors with floors at any height, doors and lifts,
  light that fades into the dark. Each new game on it gets that, the controller (the right stick, triggers and
  rumble too), menus and sound from the start (`games/ENGINE.md`).
- **A graphics check.** In the box's browser, `127.0.0.1:8091/box/games/probe/` shows what the browser gives the
  box's games: the GPU (a Pi 3's is VC4, a Pi 4's V3D 4.2, a Pi 5's V3D 7.1), WebGL, a short test, the setting a
  game would start on, and a scene drawn that way with its frame rate. Tidewing's "This box" shows the same.

## 1.1.27

- **Two first-person shooters in Games → Get more games**, free and open source, from Debian like the others,
  played offline against the computer's bots with a controller from the start:
  - **AssaultCube**: fast, with a realistic look: rifles, pistols and grenades in close maps. Its maps come from
    AssaultCube's own site as it installs (about 50 MB, checked against what Debian expects).
  - **Sauerbraten** (Cube 2): a fast arena shooter: big jumps, rockets and rifles, bot matches and its
    single-player levels. About a 1 GB download.
  - The left stick walks, the right one looks, **RT fires** and **LT aims** (Sauerbraten zooms while it's held),
    A jumps, B and Start open its menu; in AssaultCube X reloads, Y swaps weapons, LB throws a grenade and L3
    crouches; LB and RB (or X) change weapon in Sauerbraten. In Sauerbraten's menus the right stick is the
    pointer and RT chooses; AssaultCube's take the D-pad and A.
  - Both start full screen. **On a Pi 3** they draw smaller and the TV scales them up (Sauerbraten 1024×576 with a
    lighter look, AssaultCube 1280×720), and the stick turns as fast as at full size; on a Pi 4 or 5 they draw
    at up to 1080p, with Sauerbraten's own look. The size is the box's each time; anything else you change in
    their options stays (Sauerbraten's look until the card goes into another kind of board).
  - They run through XWayland: the box's screen can't hold a Wayland game's mouse still, so it would stop turning
    at the edge of the TV.
- A game the box downloads no longer leaves its packages behind on the card (Sauerbraten's would have taken
  another gigabyte).

## 1.1.26

- **Sofa's own Retro TV and Classic Cinema are the box's.** The App Store no longer lists the outside retro TV
  sites or an archive film site, and the browser's start page no longer has an archive shortcut: they were
  websites made for a mouse, and Live TV now does it with the remote, a guide and the 2000s first.
- **The box keeps itself quick, on any board.** Every page it opens (Home, Sofa, apps) measures how long each
  press of the remote takes to show on the TV. On a board that has the full look by itself, the box takes the
  light look when a fifth of the presses take a tenth of a second or more (as the player takes 720p when 1080p
  drops frames), and says so; choosing a look in Settings → Performance starts it over. A report shows each
  page's numbers, so a slow screen can be fixed from what the box saw.
- Pictures on Home and in Sofa are decoded off to the side, so a banner changing or a row filling in never
  holds up the remote.
- **A controller does more.** **LT and RT set the volume** (held: on and on), and the TV shows it, over the
  video or whatever page is open; a remote's own volume and mute keys and the phone remote's set the box's
  volume the same way. **Menu** (Start, Options) opens the options for what's in focus: on Home an app's, in
  an app the box's bar, and **while a video plays, its options**: subtitles, the sound track, speed and
  volume, chosen with the D-pad, in the player itself. X still plays and pauses; LB and RB still skip. In the
  box's own games (Gloamwell and the rest) the triggers and Start stay the game's.
- **Live TV has a channel banner, as on a TV:** the channel's number and name, what's on and what's next, when
  a programme begins and when you change channel. Sofa 1.3.0's guide picks the channel: Retro TV's 2000s are
  channels 2 to 9.

## 1.1.25

- **Gloamwell, bigger.** Six zones now, 24 floors down to the Gloamheart and more below it: the Sunken Belfry
  and the Cinderworks are new, with Sister Knell and the Kilnfather. Every guardian has its own moves, warned
  of on the ground, and grows desperate at half its HP. Thirteen kinds of creature (hounds that charge and
  stun themselves on walls, shield-bearers to go round, toads that spit, worms from below, oozes that split,
  bell-ringers that raise the dead, wisps), and crowned ones with a power of their own.
- **And deeper.** A third skill at level 5 (RT), a talent point each level for a tree of twelve, gear in five
  places and five rarities (sets among them, and relics with a power each); what you wear changes how you
  look. In Wickhollow: Vesk's forge betters your gear, a strongbox keeps it, and the notice board has tasks.
  Three saves; a Wickbearer from before moves into the first free one.
- **Make your own Wickbearer:** a name (typed with the controller), an origin that gives a head start, skin,
  hair and its colour, a beard, scar or paint, and the colour of your clothes. What you wear shows: every
  armour and helm has its own look, the weapon is in your hand, the Warden carries a shield, and rare,
  relic and set pieces have their trim, a cape and a glow.
- **Skills besides fighting:** Woodcutting (the village's trees and the great roots below), Mining (the
  veins in the walls, a metal for each zone), Crafting at Vesk's forge (bars, better hatchets and picks,
  weapons, armour, helms and rings, tonics and oil), and Hunting: Ysolde the huntress sets a creature to
  hunt, and pays in hunt marks for her mask, rare finds, and a mount. Each skill levels up to 60.
- **Mounts to win:** eight, from the guardians (now and then), from Ysolde, and one you make. L3 (the left
  stick, pressed) rides and gets down. The four that fly cross water, lava, wax and spikes.
- **Better to look at and listen to, still smooth on a Pi 3:** your lamp throws shadows past walls, torches
  flicker, water and lava move, blows spark and shake, and it has its own quiet music (Sound and options: the
  two volumes, the shake, the controller's rumble). As light to run as before: everything is drawn once and
  copied after.
- **Seven more of the box's own games:** Cinder Knight, Shadow Heist, Rune Tactics, Micro Drifters, Neon
  Brawler, Void Drifter and Cosmic Cascade, and longer Neon Dodge and Sky Hop. Each plays with the controller
  (its buttons named as yours shows them, ✕ ○ □ △ too), and draws its letters and glows once, not every frame.
  Fixed on the way: Rune Tactics and Shadow Heist didn't start, a controller couldn't start a race, Sky Hop's
  platforms scrolled away, glows wiped out what was under them, and guards saw through walls on screen.

## 1.1.23

- **Sofa Craft starts again.** A crash at its first start had left its world without its game, so every start
  after stopped at once ("Game [] could not be found"), with Luanti's own menu to get out of. The box now mends
  the world before each start (its game; its storage only where it's missing), and on a Pi 3 holds it to 30
  frames a second, much lighter. When a game stops as it starts, OK on it tries again.
- **A game gets the box.** When one starts, every page stops (Home too), the apps that aren't Sofa close on a
  1 GB box, and the browser lets go of the memory it can; Home comes back when the game ends.
- **When the box restarts by itself, the next report says why.** Its logs are kept across a restart now (24 MB
  at most; alarms such as "under-voltage" written at once), and a report shows how the start before ended and
  the Pi's own record of its power. The games' log keeps their last few starts, each marked.
- **Short of power, the TV says so** (once): a weak power supply makes a Pi freeze or restart, more so while it
  switches Wi-Fi or plays a game.
- **Retro TV puts the 2000s first** (Sofa 1.2.3), with 00s Kids TV and 00s On Air.

## 1.1.22

- **The setup in two scans.** When your phone gives the box your Wi-Fi, the box also gives it the remote's
  address through the Sofa Box service; once both are back on your Wi-Fi, the Setup Assistant carries on there
  by itself, already the remote: no last code to scan. (A new box makes its own id at its first start, so that
  address is known before it's ever online; the service takes it. Where it can't, the last code is still on
  the TV.)
- **Retro TV.** The App Store has a Retro TV section: Joey Cato's My Retro TVs, a site for each decade from the
  50s to the 2010s, channel-surfing that decade's shows and commercials on an old TV. And Live TV has Sofa's
  own Retro TV channels (Sofa 1.2.2), a decade each, with period commercials between the shows.
- **Fixes from a careful read:** a tap on the phone's touchpad after the pointer has gone to its corner only
  brings it back (it used to press whatever was in the middle of the screen); a video, an app or a game
  starting wakes the box (else the next phone key jumped back to Home); after changing channel in the box's
  player, an archive channel that runs out tunes in again to the channel you were on.
- **Reports say more, and less.** Send a report now lists when the box's player stopped by itself and why, and
  the Bluetooth pairings the box said yes or no to. A looping preview's routine messages are left out (they
  filled the last report), and the same message again is counted, not repeated.

## 1.1.21

- **The setup's phone side is the Sofa Setup Assistant.** The TV's phone panel is "Set up with your phone",
  and each code says what it really does: the first connects your phone to the box (its own Wi-Fi), the second
  opens the Setup Assistant on your phone (not "the remote"), where you choose your Wi-Fi; the last keeps your
  phone as the remote. On the phone, the assistant shows its three steps, and after the Wi-Fi, exactly what
  the last step is.
- **Our games are played with a controller first.** Neon Dodge, Pair Up and Sky Hop read the controller
  straight (the stick too: Sky Hop steers as far as it's pushed), with no wait before a held direction repeats,
  and say its buttons' names (A, or ✕ on a PlayStation controller); keys still work when there's no
  controller. Keys and a mouse stay for the games that have nothing else (Wesnoth, OpenTTD).
- New Sofa Craft worlds keep their mods' data in SQLite too (Luanti's warning about the old way).

## 1.1.20

- **A power button on the phone remote.** It puts the box to rest: what plays stops (its place kept), a game
  ends, and the TV shows the box's screensaver, the time, the weather and the art of what you've been
  watching, crossfading, the clock drifting to a new spot every minute so nothing burns into the TV (still
  pictures on a Pi 3). A touch anywhere on the phone wakes it, and so does any key on a remote or controller.
- **Internet Archive channels in Live TV** (Sofa 1.2.1): classic movies, film noir, westerns, cartoons and
  more, like TV channels, in the box's player; up and down change the channel, the film's name on screen.
- **Sofa looks like a TV app on the box** (Sofa 1.2.1): its menu is a rail down the left edge, opening into
  names when the remote goes into it, with no scroll bars and the row in focus gliding to the middle.

## 1.1.19

- **Xbox controllers pair.** An Xbox Series controller (and others) asks the box to say yes to the pairing;
  nothing on the box answered, so it stopped blinking as if paired and the box said it didn't pair. The box
  now keeps a pairing helper running that says yes while it's looking for devices (and no otherwise), is
  pairable while looking, lets a controller pair again, and loads what Bluetooth LE controllers need.
- **The TV's remote over HDMI (CEC) stops restarting.** Its service needed `ir-keytable`, which the card
  didn't have, so it crashed every few seconds; it's on the card now, and the service runs without it too.
- **Every code on the setup's first screen shows whole.** The remote's code ran under the bar at the
  bottom on a 1080p TV: the steps are one row now, the code fits the screen's height, and there's room
  for TVs that trim their edges.
- **The pointer stays out of the way, and it's the box's own.** It used to sit in the middle of the screen
  from the first start. Now it's somewhere only while the phone's touchpad is used: it starts from the
  middle, moves with the box's own acceleration (precise when slow, across the TV when quick), goes to a
  corner after a few seconds, and hides at once when a remote key is pressed. It's white with a pink glow,
  pink over what can be pressed. The phone's touchpad shows where your finger is.
- **Live TV in the box's player.** Channels play on the Pi's video chip, with "Tuning in to…"; up and down
  (or Page Up/Down) change the channel, with its name on the screen.
- **Sofa on this box is Sofa 1.2.0**, the version number catching up with everything since 1.1.0 (what's in
  it: [CHANGES.md](../../CHANGES.md)). Its Server → Updates says which commit runs and when it was made.

## 1.1.18

- **The setup is shorter and goes on by itself.** Once your phone is the remote on your Wi-Fi (the four
  codes on Hello), the TV moves on to **Your box** by itself, and joining Wi-Fi at the Internet step
  does the same. No asking for the Wi-Fi again, and no Bluetooth step: speakers, headphones and more
  controllers wait for **Settings → Remotes and Bluetooth** or **Games**, and the end of the setup says
  so. **Start**, **Next** and **Back** stay at the bottom of the screen, never below its edge.
- **Sofa Craft is on every box.** An endless world of blocks to explore, mine, build and craft in,
  first in Games, with its own picture, straight into your world with the controller. It's Luanti, the
  open-source block game, on the card from the start (a box that updates gets it too).

## 1.1.17

- **Gloamwell, the box's own game** (Games → On the box): an action-RPG dungeon crawler, made for the TV and
  the controller. The Great Wick at the bottom of Wickhollow's well has gone out; go down and find out why.
  - Three to play: the **Warden** (shield and blade), the **Ashcaller** (fire from the well) and the
    **Stalker** (knives from the dark), each with an attack, a roll and two skills.
  - Every floor is new each time you go down: rooms, monsters that get stronger the deeper you are, urns and
    chests, torches and a brazier to light. Four places below, each with its own creatures, and a guardian on
    every fourth floor who seals the stair down. Past the sixteenth, the floors go on.
  - Gold, tonics and gear: weapons, armor and charms, plain to relic, with their own powers. Hesk's stall in
    the village buys and sells; the shrine mends you; the rope (or Homeward Ash) brings you back up, and the
    well takes you straight to the deepest floor you've reached.
  - Played with any controller from the start, the hints showing its own buttons (A B X Y, or ✕ ○ □ △ on a
    PlayStation one); a keyboard works too. It's drawn in pixel art at a small size and scaled up, so it runs
    smoothly on a Pi 3, and needs no internet. Your Wickbearer is kept on the box: Continue picks up where you
    left. Hold Home to leave, as in any game.

## 1.1.16

- **Games is a games mode.** Free, open-source games that run on the box itself, installed from Games →
  **Get more games** with one press (a few minutes) and played full screen, **offline**: SuperTux, Flare (a
  dark-fantasy action RPG), Luanti (an open block world: it starts straight in your world), Neverball,
  Battle for Wesnoth, OpenTTD, and SuperTuxKart on a Pi 4 or 5. Each shows the room it takes, and the box
  checks there's room first; **Remove a game** takes it off again.
- **Controllers, recognised.** Games asks for a controller when none is connected, with how to pair an Xbox,
  PlayStation, 8BitDo or other one, and shows which kind is connected; a toast says so when one turns on.
  Generic USB controllers (buttons numbered 1 to 12) work now too, on the box's pages as well.
- **Every game works with the controller from the start, the same on every controller.** Games made for
  controllers read it themselves. For the others, the box works it for them, by the buttons' places (an
  Xbox controller's A is a PlayStation controller's ✕): the sticks walk, look around or move the pointer,
  the triggers click, the buttons are the game's keys (Luanti: jump, inventory, dig and place; Wesnoth: click,
  end the turn).
- **Hold Home for a second to come back from a game** (the Xbox or PS button, or a remote's Home).
- The card has XWayland, for games made for X; when a game stops as it starts, **Send a report** includes
  what it said.

## 1.1.15

- **USB drives are sorted like the Inbox sorts, without touching them.** Plug a drive into the box and Sofa
  on the box finds every show and movie on it, whatever its folders are called: episodes named like
  `Show.S01E02` anywhere on it join their show, folders like Movies, TV or Downloads are looked inside, and
  anything it can't identify still shows, named after the file. It's done with links in a folder on the
  box, named as the Inbox names things: nothing on the drive is moved, renamed, converted or deleted, and
  its posters stay on the box. Only what changed on the drive is looked at again; something removed drops
  out with its posters. Drives the box already had are sorted this way by themselves.
- **Episodes named with initials** (`BB.S01E01` in a `Breaking Bad` folder) join the folder's show, on drives
  and in the Inbox (they used to make a show called "BB").
- **Sofa on this box, from anywhere** (Settings): the box's own Sofa opens to the internet from the TV, like
  Sofa on any computer: a DuckDNS address or your own domain, the router asked to send the ports, a Let's
  Encrypt certificate, the internet let in, and a check from outside, each step on screen. A box that's
  open starts its Sofa when it starts. **Make it home only** closes it.
- **Sofa, open to the world:**
  - A DuckDNS address gets its certificate over DNS (DuckDNS's check record), so only port 443 needs
    opening; many internet providers block port 80.
  - **Check from outside** (Server → Internet) asks the Sofa Box service whether your address answers with
    Sofa from the internet, and says what's wrong when it doesn't (no DNS record yet, a home address,
    nothing answering, a wrong certificate, something that isn't Sofa).
  - It warns when the internet provider shares one address between homes (carrier-grade NAT) or there's a
    second router in front: no port can be opened then, and a VPN like Tailscale is the way in.
  - The guide, [docs/remote-access.md](../../docs/remote-access.md), is new: each step, the ports to
    forward, and what to do when the router or the provider is in the way.

## 1.1.14

- **The secure phone remote goes through the Sofa Box service's relay.** The QR code to keep the remote is
  `https://boxcert.edgeventure.uk/r/<box>/…`: a secure address every phone opens, at home or away. The box
  keeps a connection open to the service, and the phone's taps reach the box through it. It replaces a name
  and a Let's Encrypt certificate for every box, which had limits (50 new boxes a week for all of
  edgeventure.uk) and didn't work behind routers that block names pointing at home addresses.
  - The phone still needs the TV's code: through the relay, only the QR code's long one (24 characters);
    typing the four digits works at home only, so they can't be guessed at from the internet.
  - The remote's page comes from the service, not from boxes, and each phone's sign-in is kept to its box:
    one box can't reach another through the shared address.
  - Nothing is kept by the service; Settings → Remotes and Bluetooth switches it off.
- The phone remote page uses relative addresses (the same page at home and through the relay), and says
  "Can't reach the box" when the relay says the box is offline (not "type the code").

## 1.1.13

- **The setup's apps step is short.** Eight apps most people use (Netflix, YouTube, Prime Video, Disney+, Max,
  Hulu, Apple TV+, Spotify), all on one screen, no scrolling; the App Store has the rest. "Add N and finish"
  counts only the ones that aren't on Home yet.
- **Home scrolls like a TV's home screen.** Down brings the next row up under the top bar, title and all, the
  same place every time (it used to stop wherever the tile just fitted, often under the hints at the bottom);
  along a row, the next tile peeks in; Up goes back row by row (it used to jump to the top bar), and the top
  bar only from the first row. Smooth on every board, a Pi 3 too: the scrolling is the graphics chip's work.
- **Apps are easier with a remote.** On sites made for a mouse, the arrows move between links and buttons (the
  browser's spatial navigation), with a ring showing where you are, even on sites that hide it. Pages that
  scroll do so smoothly. Sofa's pages on the box scroll smoothly too.
- **Sharper app icons.** The box looks harder for each app's own icon (where sites keep one without saying),
  measures what it finds and keeps the sharpest; YouTube, Netflix, Spotify and Prime Video get their official
  ones. Icons have a soft shine and edge, and the one in focus lifts. Boxes fetch their apps' icons again once.
  (Fetching icons also no longer stops for good at the first site that hangs up part way.)

## 1.1.12

From setting up 1.1.11:

- **No "no network, making its own Wi-Fi" just after your phone gives the box your Wi-Fi.** Between its own
  Wi-Fi and yours the box has no address for a moment, and the TV took that for a box with no network yet.
  It now says what's happening: joining your Wi-Fi, then "Connected to … Getting the box's address there",
  then the code for the remote; or, if joining didn't work, why, and that its own Wi-Fi is coming back.
- **Fewer blank moments while the box starts.** The boot screen used to go before the box's helper was ready,
  leaving a still or black screen while the browser waited for it (long on a first start). It now stays,
  moving, until the helper answers (a minute at most), and Home follows at once. Home is dark from its very
  first frame, not blank while it loads.

## 1.1.11

- **Resuming no longer sits on a blank black screen.** When you resume something Sofa converts for the box, it
  first converts from where you left off, which can take a while; the box's player showed black meanwhile, as
  if it had hung. Its screen now says "Resuming … at 23:14", then that Sofa is getting it ready, and after 25
  seconds that Back stops it; the words go as soon as the picture moves.
- **When the box's player can't start a video, the page's own player now gets one it can play.** It used to
  ask Sofa for what the box's player plays (MKV, surround sound), which the browser can't: another black
  screen. Trailers on Sofa's pages on the box had the same problem.

## 1.1.10

- **USB drives join Sofa on the box by themselves.** Plug a drive in and, if you use Sofa on this box (This
  box), its shows and movies are in Sofa within moments, with posters and Continue watching: nothing to add
  by hand. Sofa reads the drive as it is: show folders and episodes named like `Show.S01E02` are shows (a
  "TV" or "Shows" folder holds shows), the rest are movies, loose or in folders. Nothing on the drive is
  moved or renamed; Adult and XXX folders are left out. Unplugged, its titles drop out until it's back, with
  everyone's progress kept. Server → Storage shows it as "USB, as it is"; Stop using keeps it out.

## 1.1.9

A look through every part of the box:

- **Bluetooth at the setup.** Remotes and controllers didn't show up. Every two seconds the box asked about each
  device near it one by one (a process each: dozens in a busy room, too much for a Pi 3); it now asks
  bluetoothd once for all of them. Bluetooth is switched on (unblocked) at every start, as Wi-Fi already
  was, and a device that only says what it is in its Bluetooth LE "appearance" (a remote control, a gamepad)
  is recognised by that too.
- **Quicker starts.** cloud-init (which applies Raspberry Pi Imager's settings) ran its five steps at every
  start, on a Pi 3 at the same time as the browser starting; it now switches itself off after the first.
- **Less work in the background.** The box looked for USB drives and discs by running lsblk every four
  seconds, all day; it now reads two small files and runs it only when something's plugged in or out.
- **The setup's first step fits on the TV.** The QR code and what to do sit side by side, and the whole step
  shows without scrolling (the title was cut off at the top). The setup's layout also no longer leaked onto
  the rest of the page.
- **Games show their names** (the tiles only had room for the line about them).
- **Apps whose icon is empty or white show properly.** An icon with nothing in it (some sites have one) shows
  the app's first letter on its colour; a white logo on clear gets the app's colour behind it, not white.

## 1.1.8

- **A new Home.** At the top: the time, big, the day, a hello, and what to do next (Resume what you
  were watching, with its picture behind; Open Sofa; Live TV). Beside it, **the weather**: now, the
  high and low for the next 24 hours, and the next few hours, drawn in the box's look. It's for the
  city of the box's time zone until you pick a town (Settings → Weather on Home, where °C or °F and
  Off are too). From MET Norway, Norway's weather service: free, no account, asked every half hour.
- **No blank page when an app opens.** The TV used to switch to a new app's empty page while it
  loaded. Now the app loads behind Home, which shows its icon ("Opening YouTube…"), and the TV
  switches once the app has something to show (8 seconds at most). An app that's open already comes
  straight back.
- **The first start says it's the slow one.** A new card's boot screen says the first start takes a
  few minutes and that the box may restart once by itself: just wait. Only on that start.
- Home starts with the pointer hidden (it shows when a mouse or the phone's touchpad moves it).

## 1.1.7

- **Send a report.** Settings → Help → **Send a report** (or, on the phone remote, **Something wrong?
  Send a report** under the buttons, for when the TV's menus are out of reach) sends the Sofa Box team
  what the box checks and has logged since it started, and the TV shows the report's number. In it:
  the version, board and settings, the network, Wi-Fi, Bluetooth and phone remotes, where the player
  was (not what it played), the errors of the pages open on it, and what their video players said:
  which decoder plays (the Pi's own or the processor) and why one stopped. Web addresses are cut to
  their site, files on drives to the drive, and passwords blanked: no titles, codes or passwords. It
  goes only when you press it, twice. Send it before restarting the box: a restart clears the logs.
- **Sofa on the box starts in the box's own theme.** The Sofa App has the Street theme now, and starts
  with it everywhere (a server's owner can still pick another for everyone, and each screen its own);
  on a Sofa box, it takes the box's theme.

## 1.1.6

From setting up 1.1.5 on a Pi 3:

- **The phone remote's volume buttons work.** They used a tool the box doesn't have (`pactl`); they use
  PipeWire's own (`wpctl`) now.
- **YouTube plays more smoothly on a Pi 3.** Its video chip plays H.264 only; YouTube sent VP9 or AV1, which its
  processor had to decode. On a Pi 3 (or older), pages are told those two can't play, so sites send H.264. A
  Pi 4 or 5 is left to choose.
- **The setup doesn't show the Wi-Fi step once the box is online** (your phone gave it your Wi-Fi, or a cable):
  Start goes on to Bluetooth.
- **On the box's own Wi-Fi, the phone page only sets up the Wi-Fi:** no remote tabs, and no "Add to Home
  Screen" (that page stops working once the box joins yours). The full remote, and the tip, come with the
  last code.
- **After joining your Wi-Fi, the TV waits for the box's secure address** (up to three minutes) instead of
  showing the plain one first. If getting it fails just after joining, the box tries again in 30 seconds, not
  an hour later. Where only the plain address works, the TV says how to let an iPhone open it.

## 1.1.5

- **Joining your Wi-Fi at the setup no longer loops back to "connecting".** To join your Wi-Fi, the box
  switches its own off and looks for yours. Meanwhile its 10-second network check saw a box with no Wi-Fi
  that had been "offline" for minutes, and brought the box's own Wi-Fi straight back, in the middle of the
  join, every time. It now leaves the Wi-Fi alone while a join is going on (and only one join runs at once),
  and brings its own Wi-Fi back only if the join didn't work.
- **The setup shows one code at a time, and says what it's waiting for.** Four steps on the TV, the one in
  front highlighted and the done ones ticked: join the box's Wi-Fi, open the remote, give the box your
  Wi-Fi, keep the remote. Each step shows only its own code, and goes by itself once it's done: the Wi-Fi
  code as soon as a phone joins the box's Wi-Fi, the remote's code as soon as the remote is open on it.
  Under each: "Waiting for your phone to join…", "Waiting for the remote to open on your phone…",
  "Waiting for your Wi-Fi details…", "The box is joining …: looking for it, then connecting". "Show the
  code again" buttons bring a code back. (Before, two codes sat side by side, hard to scan, and the second
  said "Didn't open? Scan this", as if phones opened the remote by themselves after the first; many don't.)
- **A sound when the box starts:** four soft notes with the opening. Settings → Picture and sound → Sound
  at start switches it off.

## 1.1.4

- **Apps fill the TV.** YouTube and other apps opened as a small square in the top-left corner of the TV. The
  box drew them at half size with doubled pixels, to look bigger from the sofa; on the Pi the doubling didn't
  take, which left a quarter of the screen. Apps now get the whole TV at its own resolution, like on any
  computer (ordinary websites look a little smaller; apps made for TVs are made for exactly that).

Still being looked into on a real box: the iPhone's sign-in sheet not opening by itself, and Bluetooth remotes
and controllers not showing up.

## 1.1.3

- **The phone's Remote tab works.** Taps and swipes on its round pad went nowhere: the pad shared its name in
  the page with the Touchpad tab's icon, and the page wired the pad up to the icon. Back, Home and the other
  buttons were fine. Checked in an iPhone's Safari: taps, OK and swipes all reach the box.
- **No confusing code swap after you give the box your Wi-Fi.** While it joins, the TV no longer shows the
  codes for the box's own Wi-Fi (they're about to stop working). Once it's joined, the TV waits the few
  seconds for the secure code instead of showing the plain one first and then swapping it.

Still being looked into on a real box: the iPhone's sign-in sheet not opening by itself, Bluetooth remotes and
controllers not showing up, and some apps (YouTube) opening in a small square in the corner of the TV.

## 1.1.2

Fixes from setting up a real box with an iPhone:

- **Joining your Wi-Fi at the setup.** The box now looks for your Wi-Fi before it joins it: just off its own
  Wi-Fi it couldn't see any network yet, and joining could fail for that alone. It answers the phone first and
  then leaves. The TV shows "Joining…", then either that it's connected, with the new code to scan right
  there, or exactly why not (the password isn't right, it can't see that Wi-Fi).
- **No phone left stranded.** The box's own Wi-Fi keeps the same name and password from one time to the next
  (it used to make a new password every time), so after a try that didn't work, your phone can join it again.
  When the phone loses the box, the remote says what to do (scan the code on the TV again) instead of only
  "Can't reach the box".
- **The phone's Remote tab** (arrows, OK, Back) sends its keys straight to the page on the TV, the way the
  Touchpad's clicks already got through. OK carries a real Enter, which some pages need to press a button.
- **Remotes and game controllers over Bluetooth** go to the screen through a device that's now a full keyboard;
  with only a handful of keys it may not have been taken for one.

Still being looked into on a real box: the iPhone's sign-in sheet not opening by itself on the box's own Wi-Fi,
and Bluetooth remotes and controllers not showing up during the setup.

## 1.1.1

- **The secure phone remote is there right after the setup.** When you give a new box your Wi-Fi during its
  setup, it now asks for its name and certificate straight away (it used to wait up to 10 minutes). Until
  then the remote on your home Wi-Fi was a plain http:// page, which iPhones with Safari's Not Secure
  Connection Warning on refuse, halfway through the setup. A box that comes online any other way (a cable
  plugged in later, a router back from a restart) notices within 30 seconds.
- **The boot screen shows the version**, small under SOFA BOX ("OS 1.1.1"). It follows the box's updates.
- **A new box's boot screen is all Street**, the default theme. Until a theme was picked, it had Street's
  colours with another theme's lettering and logo.
- Certificate requests from a Mac's openssl (LibreSSL) name their curve, so Let's Encrypt accepts them.

## 1.1.0

- **A secure (https) phone remote at home.** Once the box is online it gets a name of its own,
  `<random>.box.edgeventure.uk`, pointed at its address on your network, and a real certificate for it,
  from the Sofa Box certificate service. Phones whose browser only opens secure pages (an iPhone with
  Safari's Not Secure Connection Warning on) can use the remote at home. The QR code uses the new address
  by itself; where the router blocks such names, it stays http://. Settings → Remotes and Bluetooth shows
  it and can switch it off. The box sends only a random id and its home address; its key stays on the box.

## 1.0.2

- **The remote opens by itself at the setup.** The box's own Wi-Fi now works like a hotel's: when a phone
  joins it (the first QR code), the phone pops up its sign-in sheet, and the sheet is the remote, already
  paired. The second QR code is only needed if it doesn't open.
- That sheet takes the box's page even on an iPhone with Safari's "Not Secure Connection Warning"
  (HTTPS only) switched on, which refused it ("Navigation failed… HTTPS-Only").

## 1.0.1

- **The setup's phone code no longer waits for ever on a box with no network.** A card written without
  Raspberry Pi Imager's settings starts with Wi-Fi switched off (Raspberry Pi OS does that until a
  country is set), so the box couldn't make its own Wi-Fi for the phone, and the setup's spinner never
  ended. The box now switches Wi-Fi on by itself at every start.
- If the box still can't make its own Wi-Fi, the setup says so, with what to do (a network cable, or a
  USB keyboard), instead of a spinner. It keeps trying by itself.
- iPhones can join the box's own Wi-Fi (the Pi's Wi-Fi chip needed one setting changed for them).

## 1.0.0

The first numbered Sofa Box OS.

- **Setup without a controller.** The first screen shows a QR code: scan it with a phone and the phone
  is the remote, keyboard and touchpad. A Fire TV remote pairs by holding Home for 10 seconds. With no
  cable and no Wi-Fi, the box makes its own Wi-Fi so the phone can reach it and give it the home Wi-Fi.
- **The setup:** Hello (what you're holding), Internet, Bluetooth, Your box (name, time zone, look), Apps.
- **Sofa from anywhere:** a Sofa at home, a share link on the internet, Sofa on the box itself (free
  Live TV, USB drives, no other computer), or Jellyfin, Emby or Plex. Ask every time, or remember.
- **USB drives, DVDs, Blu-rays and music CDs** play from Home.
- **Popular streaming apps** in the App Store, with proper icons, and a new Home.
- **Made for small boards:** it finds out what it runs on (Pi 3, 4 or 5; 1 to 8 GB) and adapts; the
  app in front gets the box, apps in the background sleep.
- **Fills the TV:** pages are drawn at the TV's full size (the setup was a small square in a corner).
- **Settings → Software:** which Sofa Box OS it is, a note when a newer one is out, Update the box, and
  Reset to how it came (for a new owner).
- **Fixes in this version:** Update and Reset no longer stop half way; after a power cut or a router
  restart, a box that knows its Wi-Fi waits for it instead of switching to its own; opening Sofa on the
  box the first time says it's starting.
