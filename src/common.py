from __future__ import annotations

import sys
import io
# Standard library imports
# import copy
# import itertools
import math
from pathlib import Path

# Third-party imports
import numpy as np
import pandas as pd
from peek import peek # noqa: F401

from pyqtgraph.Qt import QtCore
from PySide6.QtPrintSupport import QPrinter, QPrintDialog
from PySide6.QtGui import QFont, QTextDocument
from PySide6.QtWidgets import (
	QDialog,
	QInputDialog,
	QMessageBox,
	QTableWidget,
	QTableWidgetItem,
)
from scipy.stats import spearmanr
from sklearn import manifold

# Local application imports
from dialogs import SetValueDialog

from constants import (
	EXHAUSTED_EVALUATIONS,
	MAXIMUM_NUMBER_OF_DIMENSIONS_FOR_PLOTTING,
	MAXIMUM_NUMBER_OF_EVALUATORS,
	MINIMUM_SIZE_FOR_PLOT,
	MUST_HAVE_TWO_FIELDS,
	REQUIRED_NUMBER_OF_FIELDS_IN_CONFIGURATION_FILE_LINE,
)
from exceptions import (
	DependencyError,
	InconsistentInformationError,
	MissingInformationError,
	# SelectionError,
	SpacesError,
	# UnderDevelopmentError,
	UnknownTypeError,
)

from geometry import PlotExtremes
from typing import Any, TextIO, TYPE_CHECKING, cast

if TYPE_CHECKING:
	from collections.abc import Callable, Mapping
	from command_state import CommandState
	from spaces import Status
	from features import (
		ConfigurationFeature,
		CorrelationsFeature,
		EvaluationsFeature,
		IndividualsFeature,
		SimilaritiesFeature,
		TargetFeature,
	)
# from experimental import RepresentationOfPoints

# ---------------------------------------------------------------------------


class Spaces:
	def __init__(self, parent: Status, director: Status) -> None:
		self.parent = parent
		self._director = director
		self._reference_points_established: bool = False

		self.plot_ranges = PlotExtremes()
		self.presentation_layer: str = "Matplotlib"

		self.item_names: list[str] = []
		self.item_labels: list[str] = []
		self.range_items: range = range(0)

		self.values: list = [float]

		#
		self.best_stress: float = -1.0
		self.ndim: int = 0
		self.hor_dim: int = 0
		self.vert_dim: int = 1
		self.show_bisector: bool = False
		self.show_connector: bool = False
		self.show_just_reference_points: bool = False
		self.show_reference_points: bool = False
		# Not clear if this is ever used
		self.show_respondent_points: bool = False
		self.point_size: int = 3  # the size of the dots representing
		self.axis_extra: float = 0.1  # to keep points from falling on the edge
		self.displacement: float = 0.04  # to improve visibility

		self.vector_head_width: float = 0.05
		self.vector_width: float = 0.01
		self.battleground_size: float = 0.25
		# self.battleground_size defines a battleground sector as a percent
		# of connector on each side of bisector
		self.core_tolerance: float = 0.2
		self.plot_presentation_layer: list[str] = []
		#
		self.max_cols: int = 10
		self.width: int = 8  # had been 8 in other class
		self.decimals: int = 2  # had been 2 in other class

		self._use_metric = None
		self._min_stress: pd.DataFrame = pd.DataFrame(
			columns=pd.Index(["Dimensionality", "Best Stress"])
		)
		self.shepard_axis: str = ""
		self.shepard_measure: str = "values"
		self.standardize_multiplier: float = 1.0
		self.point_to_plot_index: int = 0
		self.focal_index: int = 0
		self.point_index: int = 0
		self.cutoff: float = 0.0
		self.redone_command_name: str = ""
		self.undone_command_name: str = ""
		self.commands_executed: int = 0
		self.script_file_name: str = ""
		self.name_of_file_written_to: str = ""
		self.script_lines: list[str] = []
		self.file_name: str = ""

		return

	# ------------------------------------------------------------------------

	def initiate_command_processes(self) -> None:
		"""Initialize standard command processes.

		This consolidates the first three steps that every command performs:
		1. Record command as selected and in process
		2. Optionally explain what the command does
		3. Check for dependency problems
		"""
		self.record_command_as_selected_and_in_process()
		self.optionally_explain_what_command_does()
		self.detect_dependency_problems()

	# ------------------------------------------------------------------------

	def record_command_as_selected_and_in_process(self) -> None:
		"""The start method is called at the beginning of each command to
		indicate that the command is in process.
		"""
		# Clear obtained parameters from previous command
		self._director.obtained_parameters.clear()

		self._director.spaces_statusbar.showMessage(
			f"Starting {self._director.command} command", 80000
		)
		self._director.commands_used.append(self._director.command)
		self._director.command_exit_code.append(-1)  # -1 command is in process
		self._director.command_states.append(None)  # Updated when state pushed
		print(f"\nStarting {self._director.command} command: \n")

		active_commands = ( # noqa: F841
			"Center", "Cluster", "Compare", "Configuration", "Correlations",
			"Deactivate", "Evaluations", "Factor analysis",
			"Factor analysis machine learning", "Grouped data", "Individuals",
			"Invert", "Line of sight", "MDS", "Move",
			"Open sample design", "Open sample repetitions",
			"Open sample solutions", "Open scores",
			"Principal components",
			"Redo",  "Reference points", "Rescale", "Rotate",
			"Sample designer", "Sample repetitions", "Score individuals",
			"Settings - display sizing", "Settings - layout options",
			"Settings - plane", "Settings - plot settings",
			"Settings - presentation layer", "Settings - segment sizing",
			"Settings - vector sizing", "Similarities", "Standardize",
			"Target", "Tester", "Uncertainty", "Undo", "Varimax")
		interactive_only_commands = ( # noqa: F841
			"Create", "New grouped data")
		script_commands = ( # noqa: F841
			"Open script", "Save script", "View script")
		passive_commands = ( # noqa: F841
			"About", "Alike", "Base", "Battleground", "Contest",
			"Convertible", "Core supporters", "Directions",
			"Distances", "Exit", "First dimension","Help", "History", "Joint",
			"Likely supporters",
			"Paired", "Print configuration", "Print correlations",
			"Print evaluations", "Print grouped data", "Print individuals",
			"Print sample design", "Print sample repetitions",
			"Print sample solutions", "Print scores",
			"Print similarities", "Print target", "Ranks differences",
			"Ranks distances", "Ranks similarities",
			"Save configuration",
			"Save correlations", "Save individuals", "Save sample design",
			"Save sample repetitions", "Save sample solutions",
			"Save scores", "Save similarities","Save target",
			"Second dimension", "Segments","Shepard",
			"Status", "Stress contribution", "Terse", "Vectors", "Verbose",
			"View configuration", "View correlations", "View custom",
			"View distances", "View evaluations", "View grouped data",
			"View individuals", "View point uncertainty", "View sample design",
			"View sample repetitions", "View sample solutions", "View scores",
			"View similarities", "View spatial uncertainty",
			"View target")

	# ------------------------------------------------------------------------

	def optionally_explain_what_command_does(self) -> str:
		from dictionaries import explain_dict  # noqa: PLC0415
		msg = explain_dict[self._director.command]

		return msg

	# ------------------------------------------------------------------------

	def detect_dependency_problems(self) -> None:
		"""Check if command's required dependencies are satisfied.

		Delegates to dependency_checker which uses command_dependencies_dict
		to look up and test required dependencies.
		"""
		self._director.dependency_checker.detect_dependency_problems()

	# ------------------------------------------------------------------------

	def create_sample_design_analysis_table(self) -> pd.DataFrame:
		"""Create a DataFrame containing sample design analysis data.

		This function processes the sample design frequencies data and creates
		a structured DataFrame with counts and percentages for selected and
		not selected cases across repetitions.

		Returns:
			pd.DataFrame: Analysis table with columns for repetition number,
			selected counts and percentages, and not selected counts and
			percentages.
		"""
		# Get the number of repetitions
		nrepetitions = self._director.uncertainty_active.nrepetitions

		# Initialize our results DataFrame
		sample_design_analysis_df = pd.DataFrame(
			columns=pd.Index([
				"Repetition",
				"Selected Count",
				"Selected Percent",
				"Not Selected Count",
				"Not Selected Percent",
			])
		)

		# Get the frequencies data
		frequencies_df = (
			self._director.uncertainty_active.sample_design_frequencies
		)

		# Process each repetition
		for repetition in range(1, nrepetitions + 1):
			# Filter data for this repetition
			rep_data = frequencies_df[
				frequencies_df["Repetition"] == repetition
			]

			# Get selected row (True) and not selected row (False)
			selected_row = rep_data[rep_data["Selected"] == True]  # noqa: E712
			not_selected_row = rep_data[rep_data["Selected"] == False]  # noqa: E712

			# Extract counts
			selected_count = (
				selected_row["Count"].to_numpy()[0]
				if not selected_row.empty
				else 0
			)
			not_selected_count = (
				not_selected_row["Count"].to_numpy()[0]
				if not not_selected_row.empty
				else 0
			)

			# Calculate total and percentages
			total = selected_count + not_selected_count
			selected_percent = (
				(selected_count / total * 100) if total > 0 else 0
			)
			not_selected_percent = (
				(not_selected_count / total * 100) if total > 0 else 0
			)

			# Add row to results DataFrame
			sample_design_analysis_df.loc[len(sample_design_analysis_df)] = [
				repetition,
				selected_count,
				selected_percent,
				not_selected_count,
				not_selected_percent,
			]
		self._director.uncertainty_active.sample_design_analysis_df = (
			sample_design_analysis_df
		)
		return sample_design_analysis_df

# ------------------------------------------------------------------------
	def _print_sample_design_analysis_results(self) -> None:
		"""Print sample design analysis results with fixed-width columns
		and proper alignment.
		"""

		df = self._director.uncertainty_active.sample_design_analysis_df

		# Fixed-width string constants
		header1 = "                Selected       Not Selected      "
		header2 = "Repetition      N      %        N      %      "
		separator = "-------------------------------------------"

		# Print headers and separator
		print("\n" + header1)
		print(header2)
		print(separator)

		# Print each row of data with fixed spacing
		for _, row in df.iterrows():
			print(
				f"{int(row['Repetition']):10d}  "
				f"{int(row['Selected Count']):6d}  "
				f"{row['Selected Percent']:5.2f}   "
				f"{int(row['Not Selected Count']):6d}  "
				f"{row['Not Selected Percent']:5.2f}"
			)

		return
	# ------------------------------------------------------------------------

	def create_solutions_table(self) -> pd.DataFrame:
		# Use the solutions_stress_df DataFrame directly
		uncertainty_analysis_df = (
			self._director.uncertainty_active.solutions_stress_df
		)

		return uncertainty_analysis_df

	# ------------------------------------------------------------------------

	def get_focal_item_from_user_initialize_variables(self) -> None:
		self.no_selection_error_title = "Selection required"
		self.no_selection_error_message = "Nothing has been selected"

	# ------------------------------------------------------------------------

	def get_focal_item_from_user(
		self, title: str, label: str, items: list[str]
	) -> int:
		# director: Status) -> int:
		"""
		Displays a dialog for the user to select a focal item from a list of
		items.

		Args:
			title (str): The title for the dialog box
			label (str): The instructional text to display in the dialog
			items (list): List of item names to choose from

		Returns:
			int: The index of the selected item, or -1 if no item was selected

		"""

		self.get_focal_item_from_user_initialize_variables()

		dialog = QInputDialog()
		dialog.setWindowTitle(title)
		dialog.setLabelText(label)
		dialog.setComboBoxItems(items)
		dialog.setComboBoxEditable(False)

		# Select the first item as default if items exist
		if items:
			dialog.setTextValue(items[0])

		if dialog.exec() == QDialog.DialogCode.Accepted:
			selected_item = dialog.textValue()
			if selected_item in items:
				index_selected_item = items.index(selected_item)
		else:
			raise SpacesError(
				self.no_selection_error_title, self.no_selection_error_message
			)

		return index_selected_item

	# ------------------------------------------------------------------------

	def use_plot_ranges(self) -> tuple[float, float, float, float]:
		hor_max = self._director.common.plot_ranges.hor_max
		hor_min = self._director.common.plot_ranges.hor_min
		vert_max = self._director.common.plot_ranges.vert_max
		vert_min = self._director.common.plot_ranges.vert_min

		return hor_max, hor_min, vert_max, vert_min

	# ------------------------------------------------------------------------

	def in_group(
		self,
		segments: pd.DataFrame,
		nscored: int,
		score: str,
		group_name: str,
		group_code: set,
	) -> list:
		in_group_list = [
			segments.loc[ind, score]
			for ind in range(nscored)
			if segments.loc[ind, group_name] in group_code
		]
		return in_group_list

	# ------------------------------------------------------------------------

	def not_in_group(
		self,
		segments: pd.DataFrame,
		nscored: int,
		score: str,
		group_name: str,
		group_code: set,
	) -> list:
		not_in_group_list = [
			segments.loc[ind, score]
			for ind in range(nscored)
			if segments.loc[ind, group_name] not in group_code
		]
		return not_in_group_list

	# -----------------------------------------------------------------------

	def set_axis_extremes_based_on_coordinates(
		self, coordinates: pd.DataFrame
	) -> None:
		"""Set the maximum and minimum values for the x and y axes.

		This function calculates appropriate axis limits based on the
		coordinates.
		Needed when coordinates may not match the previously established
		extremes.
		"""
		if (
			self._director.common.have_scores()
			and self._director.scores_active.hor_max == 0.0
			and self._director.scores_active.hor_min == 0.0
		):
			numpy_scores = self._director.scores_active.scores.iloc[
				:, 1:3
			].to_numpy()

			score_max = np.amax(numpy_scores)
			score_min = np.amin(numpy_scores)

			score_max = max(score_max, abs(score_min))

			score_int_max = math.ceil(score_max)
			self._director.scores_active.hor_max = score_int_max
			self._director.scores_active.hor_min = -score_int_max
			self._director.scores_active.vert_max = score_int_max
			self._director.scores_active.vert_min = -score_int_max
			self._director.scores_active.offset = 0.03 * score_int_max

		scores_hor_max = self._director.scores_active.hor_max
		scores_hor_min = self._director.scores_active.hor_min
		scores_vert_max = self._director.scores_active.vert_max
		scores_vert_min = self._director.scores_active.vert_min
		scores_offset = self._director.scores_active.offset

		score_int_max: float = 0.0
		# coordinates = pd.DataFrame(coordinates)
		num_conf = np.array(coordinates)

		conf_max = np.amax(num_conf)
		conf_min = np.amin(num_conf)

		conf_max = max(conf_max, abs(conf_min))
		vals = [conf_max, score_int_max]
		the_max = max(vals)
		if the_max < MINIMUM_SIZE_FOR_PLOT:
			plot_max = MINIMUM_SIZE_FOR_PLOT
		else:
			plot_max = math.ceil(the_max)

		if self._director.common.have_scores() and scores_hor_max > plot_max:
			hor_max = scores_hor_max
			hor_min = scores_hor_min
			vert_max = scores_vert_max
			vert_min = scores_vert_min
			offset = scores_offset
		else:
			hor_max = plot_max
			hor_min = -plot_max
			vert_max = plot_max
			vert_min = -plot_max
			offset = 0.03 * plot_max

		self._director.common.plot_ranges = PlotExtremes(
			hor_max, hor_min, vert_max, vert_min, offset
		)

		return

	# ------------------------------------------------------------------------

	def read_configuration_type_file_initialize_variables(
		self, file_name: str, configuration_type: str
	) -> None:
		self.conf_file_not_found_title = configuration_type
		self.conf_file_not_found_message = f"File not found: \n{file_name}"

	# ------------------------------------------------------------------------

	def read_configuration_type_file[
		ConfigurationType: (ConfigurationFeature, TargetFeature)
	](
		self, file_name: str, feature_class: type[ConfigurationType]
	) -> ConfigurationType:
		"""Read a configuration-format file into a new feature.

		feature_class is the feature to build (ConfigurationFeature or
		TargetFeature); its name, without "Feature", titles any errors.
		"""
		_director = self._director
		configuration_type = feature_class.__name__.removesuffix("Feature")

		self.read_configuration_type_file_initialize_variables(
			file_name, configuration_type
		)

		try:
			with Path(file_name).open() as file_handle:
				ndim, npoint = self.read_configuration_type_file_sizes(
					file_handle, configuration_type
				)
				dim_labels, dim_names, point_labels, point_names = (
					self.read_configuration_type_file_dictionary(
						file_handle, ndim, npoint
					)
				)
				point_coords = self.read_configuration_type_file_coordinates(
					file_handle, npoint, point_names, ndim, dim_labels
				)
		except FileNotFoundError:
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.conf_file_not_found_title,
				self.conf_file_not_found_message,
			) from None

		destination = feature_class(_director)
		destination.ndim = ndim
		destination.npoint = npoint
		destination.range_dims = range(ndim)
		destination.range_points = range(npoint)
		destination.dim_labels = dim_labels
		destination.dim_names = dim_names
		destination.point_labels = point_labels
		destination.point_names = point_names
		destination.point_coords = point_coords
		# Initialize horizontal and vertical axis names to first two dimensions
		if ndim >= 1:
			destination.hor_axis_name = dim_names[0]
		if ndim >= MAXIMUM_NUMBER_OF_DIMENSIONS_FOR_PLOTTING:
			destination.vert_axis_name = dim_names[1]
		# peek("Was Meghan right - did it get here?"
		# 	" This is ok when no problem"
		# 	" This is not ok when bad file name or file not found")
		return destination

	# ------------------------------------------------------------------------

	def read_configuration_type_file_sizes_initialize_variables(
		self, file_handle: TextIO, configuration_type: str
	) -> None:
		self.empty_header_error_title = configuration_type
		self.empty_header_error_message = (
			"The header line is empty in file:."
			f"\n{getattr(file_handle, 'name', '<unknown file>')}"
		)
		self.not_configuration_file_error_title = configuration_type
		self.not_configuration_file_error_message = (
			"File is not a configuration file:"
			f"\n{getattr(file_handle, 'name', '<unknown file>')}"
		)
		self.not_found_error_title = configuration_type
		self.not_found_error_message = f"File not found: \n{file_handle}"

	# ------------------------------------------------------------------------

	def read_configuration_type_file_sizes(
		self, file_handle: TextIO, configuration_type: str
	) -> tuple[int, int]:
		self.read_configuration_type_file_sizes_initialize_variables(
			file_handle, configuration_type
		)

		try:
			header = file_handle.readline()
			if len(header) == 0:
				self.event_driven_automatic_restoration()
				raise SpacesError(
					self.empty_header_error_title,
					self.empty_header_error_message,
				) from None
			if header.lower().strip() != "configuration":
				self.event_driven_automatic_restoration()
				raise SpacesError(
					self.not_configuration_file_error_title,
					self.not_configuration_file_error_message,
				) from None
			dim = file_handle.readline()
			dim_list = dim.strip().split()
			expected_dim = int(dim_list[0])
			expected_points = int(dim_list[1])
			ndim = expected_dim
			npoint = expected_points
		except FileNotFoundError as err:
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.not_found_error_title, self.not_found_error_message
			) from err

		return (ndim, npoint)

	# ------------------------------------------------------------------------

	def read_configuration_type_file_dictionary_initialize_variables(
		self, npoint: int
	) -> None:
		self.shape_error_title = "Configuration"
		self.shape_error_message = (
			"Line two of the configuration file is not valid.\n"
			"Expected number of dimensions and number of points."
		)
		self.inconsistency_error_title = "Configuration"
		self.inconsistency_error_message = f"Expected {npoint} point lines"
		self.needs_two_fields_error_title = "Configuration"
		self.needs_two_fields_error_message = (
			"Invalid point format, expected 'label;name' format"
		)
		self.unexpected_line_error_title = "Configuration"
		self.unexpected_line_error_message = (
			"Unexpected content after point definitions but"
			"  before coordinates"
		)

	# -- ---------------------------------------------------------------------

	def read_configuration_type_file_dictionary(
		self, file_handle: TextIO, ndim: int, npoint: int
	) -> tuple[list[str], list[str], list[str], list[str]]:
		dim_labels = []
		dim_names = []
		point_labels = []
		point_names = []

		self.read_configuration_type_file_dictionary_initialize_variables(
			npoint
		)

		# Read dimension lines
		for i in range(ndim):  # noqa: B007
			line = file_handle.readline().rstrip("\n")
			if not line:
				self.event_driven_automatic_restoration()
				raise SpacesError(
					self.shape_error_title, self.shape_error_message
				)
			parts = line.split(";")
			if (
				len(parts)
				!= REQUIRED_NUMBER_OF_FIELDS_IN_CONFIGURATION_FILE_LINE
			):
				self.event_driven_automatic_restoration()
				raise SpacesError(
					self.shape_error_title, self.shape_error_message
				)
			dim_label, dim_name = parts
			dim_labels.append(dim_label)
			dim_names.append(dim_name)

		# Read point lines
		for i in range(npoint):  # noqa: B007
			line = file_handle.readline().rstrip("\n")
			if not line:
				self.event_driven_automatic_restoration()
				raise InconsistentInformationError(
					self.inconsistency_error_title,
					self.inconsistency_error_message,
				)
			parts = line.split(";")
			if len(parts) != MUST_HAVE_TWO_FIELDS:
				self.event_driven_automatic_restoration()
				raise InconsistentInformationError(
					self.needs_two_fields_error_title,
					self.needs_two_fields_error_message,
				)
			point_label, point_name = parts
			point_labels.append(point_label)
			point_names.append(point_name.strip())

		# Check if there are unexpected additional lines before coordinates
		pos_before_extra = file_handle.tell()
		extra = file_handle.readline().strip()
		if extra and not any(c.isdigit() for c in extra):
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.unexpected_line_error_title,
				self.unexpected_line_error_message,
			)

		# Seek back to the position before reading the extra line
		file_handle.seek(pos_before_extra)

		return dim_labels, dim_names, point_labels, point_names

	# ------------------------------------------------------------------------

	def read_configuration_type_file_coordinates_initialize_variables(
		self,
	) -> None:
		self.unexpected_number_of_lines_error_title = "Configuration"
		self.unexpected_number_of_lines_error_message = (
			"Unexpected number of coordinate lines in the configuration file\n"
			"Expected {npoint} coordinate lines"
		)
		self.unexpected_number_of_coordinates_error_title = "Configuration"
		self.unexpected_number_of_coordinates_error_message = (
			"Number of coordinates does not match number of dimensions"
		)
		self.invalid_coordinate_error_title = "Configuration"
		self.invalid_coordinate_error_message = (
			"Invalid numeric value in coordinates"
		)
		self.unexpected_extra_error_title = "Configuration"
		self.unexpected_extra_error_message = (
			"Unexpected content after coordinates section"
		)
		self.unable_to_read_coordinates_error_title = "Configuration"
		self.unable_to_read_coordinates_error_message = (
			"File is not readable as a configuration file"
		)

	# ------------------------------------------------------------------------

	def read_configuration_type_file_coordinates(
		self,
		file_handle: TextIO,
		npoint: int,
		point_names: list[str],
		ndim: int,
		dim_labels: list[str],
	) -> pd.DataFrame:
		self.read_configuration_type_file_coordinates_initialize_variables()

		try:
			# Read coordinates data from file
			coords_data = []
			for i in range(npoint):  # noqa: B007
				line = file_handle.readline().strip()
				if not line:
					self.event_driven_automatic_restoration()
					raise InconsistentInformationError(  # noqa: TRY301
						self.unexpected_number_of_lines_error_title,
						self.unexpected_number_of_lines_error_message,
					)

				values = [val for val in line.split() if val]

				# Verify we have the expected number of values
				if len(values) != ndim:
					self.event_driven_automatic_restoration()
					raise InconsistentInformationError(  # noqa: TRY301
						self.unexpected_number_of_coordinates_error_title,
						self.unexpected_number_of_coordinates_error_message,
					)

				# Convert values to floats
				try:
					coords = [float(val) for val in values]
				except ValueError as err:
					self.event_driven_automatic_restoration()
					raise SpacesError(
						self.invalid_coordinate_error_title,
						self.invalid_coordinate_error_message,
					) from err
				coords_data.append(coords)

			# Check if there's unexpected content after coordinates
			extra = file_handle.readline().strip()
			if extra:
				self.event_driven_automatic_restoration()
				raise SpacesError(  # noqa: TRY301
					self.unexpected_extra_error_title,
					self.unexpected_extra_error_message,
				)

			# Handle ndim=1 case specially
			if ndim == 1:
				# For one-dimensional data, create DataFrame with single
				#  column properly
				# Extract the scalar values from each single-element list
				simple_values = [coord[0] for coord in coords_data]
				point_coords = pd.DataFrame(
					simple_values,  # Use the extracted values directly
					index=pd.Index(point_names),
					columns=pd.Index(dim_labels),
				)
			else:
				# For multi-dimensional data, use standard approach
				point_coords = pd.DataFrame(
					coords_data,
				index=pd.Index(point_names),
				columns=pd.Index(dim_labels)
				)
		except Exception as e:
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.unable_to_read_coordinates_error_title,
				self.unable_to_read_coordinates_error_message,
			) from e

		return point_coords

	# ----------------------------------------------------------------------

	def create_plot_for_tabs_initialize_variables(self, plot_type: str) \
		-> None:

		self.unknown_plot_type_error_title = "Unknown plot type"
		self.unknown_plot_type_error_message = (
			f"Plot type '{plot_type}' is not recognized."
			" Please check the plot type and try again."
		)

	# ----------------------------------------------------------------------

	def create_plot_for_tabs(self, plot_type: str) -> None:
		# Skip plots needed for user choice when running a script
		plots_needed_for_choice = ["cutoff", "sorted_stress_contributions"]
		if plot_type in plots_needed_for_choice and \
			self._director.executing_script:
			return
		common_plot_types = [
		"differences",
		"scree",
		"scree_factor",
		"shepard",
		"conf_w_scree",
	]
		if self._director.common.presentation_layer == "PyQtGraph":
			try:
				if plot_type in common_plot_types:
					getattr(
						self._director.pyqtgraph_common,
						f"request_{plot_type}_plot_for_tabs_using_pyqtgraph",
					)()
				else:
					getattr(
						self._director.pyqtgraph_plotter,
						f"request_{plot_type}_plot_for_tabs_using_pyqtgraph",
					)()
			except UnknownTypeError:
				getattr(
					self._director.matplotlib_plotter,
					f"request_{plot_type}_plot_for_tabs_using_matplotlib",
				)()
		elif self._director.common.presentation_layer == "Matplotlib":
			if plot_type in common_plot_types:
				getattr(
					self._director.matplotlib_common,
					f"request_{plot_type}_plot_for_tabs_using_matplotlib",
				)()
			else:
				getattr(
					self._director.matplotlib_plotter,
					f"request_{plot_type}_plot_for_tabs_using_matplotlib",
				)()
				
		self._director.set_focus_on_tab("Plot")

	# ------------------------------------------------------------------------

	def duplicate_in_different_structures(
		self,
		values: list[list[float]],
		item_names: list[str],
		item_labels: list[str],
		nreferent: int,
		value_type: str | None,
	) -> (tuple)[
		pd.DataFrame, dict, list, list[list[float]], list, int, range, range
	]:
		
		values_as_dict: dict = {}
		values_as_list: list = []
		values_as_square: list[list[float]] = []

		a_item_name: list[str] = []  # the name of the first item
		b_item_name: list[str] = []  # the name of the second item
		a_item_label: list[str] = []  # the label of the first item
		b_item_label: list[str] = []  # the label of the second item

		# Validate input: lower triangular matrix should have nreferent-1 rows
		expected_rows = nreferent - 1

		if len(values) != expected_rows:
			print("Raising SpacesError due to invalid structure")
			title = "Invalid lower triangular matrix structure"
			message = (
				f"Expected {expected_rows} rows for {nreferent} items, "
				f"but got {len(values)} rows.\n"
				f"value_type={value_type}"
			)
			raise SpacesError(title, message)

		from_points = range(1, nreferent)
		for an_item in from_points:
			to_points = range(an_item)
			for another_item in to_points:
				values_as_list.append(values[an_item - 1][another_item])
				new_key = str(
					item_labels[another_item] + "_" + item_labels[an_item]
				)
				a_item_label.append(item_labels[another_item])
				b_item_label.append(item_labels[an_item])
				a_item_name.append(item_names[another_item])
				b_item_name.append(item_names[an_item])

				values_as_dict[new_key] = values[an_item - 1][another_item]

		ndyad = nreferent * (nreferent - 1) / 2
		ndyad = int(ndyad)
		range_dyads = range(ndyad)

		# Sort the pairs based on value_type
		if value_type == "similarities":
			# For similarities, sort in descending order (highest first)
			sorted_values_w_pairs = sorted(
				zip(
					values_as_list,
					a_item_label,
					b_item_label,
					a_item_name,
					b_item_name,
					strict=True,
				),
				reverse=True,
			)
		else:
			# For dissimilarities or other types, sort in ascending\
			#  order (lowest first)
			sorted_values_w_pairs = sorted(
				zip(
					values_as_list,
					a_item_label,
					b_item_label,
					a_item_name,
					b_item_name,
					strict=True,
				)
			)

		range_items = range(len(item_labels))
		for each_item in range_items:
			values_as_square.append([])
			for other_item in range_items:
				if each_item == other_item:
					values_as_square[other_item].append(0.0)
				elif each_item < other_item:
					index = str(
						item_labels[each_item] + "_" + item_labels[other_item]
					)

					values_as_square[each_item].append(values_as_dict[index])
				else:
					index = str(
						item_labels[other_item] + "_" + item_labels[each_item]
					)
					values_as_square[each_item].append(values_as_dict[index])
		values_as_dataframe = pd.DataFrame(
			values_as_square,
			columns=pd.Index(item_names),
			index=pd.Index(item_names)
		)

		return (
			values_as_dataframe,
			values_as_dict,
			values_as_list,
			values_as_square,
			sorted_values_w_pairs,
			ndyad,
			range_dyads,
			range_items,
		)

	# ------------------------------------------------------------------------
	@staticmethod
	def error(title: str, message: str) -> None:
		# positional arguments had been message and feedback
		# these are now title and message

		if title is not None:
			QMessageBox.warning(QMessageBox(), title, message)
		return

	# ------------------------------------------------------------------------

	def have_active_configuration(self) -> bool:
		return not self._director.configuration_active.point_coords.empty

	# ------------------------------------------------------------------------

	def have_alike_coords(self) -> bool:
		from associationsmenu import AlikeCommand  # noqa: PLC0415
		return (
			self._director.current_command is not None
			and isinstance(self._director.current_command, AlikeCommand)
			and len(self._director.current_command.a_x_alike) != 0
		)

	# ------------------------------------------------------------------------

	def have_clusters(self) -> bool:
		return (
			self._director.scores_active.cluster_labels is not None
			and self._director.scores_active.cluster_centers is not None
		)

	# ------------------------------------------------------------------------

	def have_correlations(self) -> bool:
		#
		# Checks if correlations data is empty
		#
		return len(self._director.correlations_active.correlations) != 0

	# ------------------------------------------------------------------------

	def have_distances(self) -> bool:
		#
		# Checks if self.distances is empty
		#
		return len(self._director.configuration_active.distances) != 0

	# ------------------------------------------------------------------------

	def have_ranks_distances(self) -> bool:
		#
		# Checks if ranked_distances is empty
		#
		return len(
			self._director.configuration_active.ranked_distances
		) != 0

	# ------------------------------------------------------------------------

	def have_ranks_similarities(self) -> bool:
		#
		# Checks if ranked_similarities is empty
		#
		return (
			self._director.similarities_active is not None
			and len(
				self._director.similarities_active.ranked_similarities) != 0
		)

	# ------------------------------------------------------------------------

	def have_evaluations(self) -> bool:
		#
		# Checks if evaluations data is empty
		#
		return not self._director.evaluations_active.evaluations.empty

	# ------------------------------------------------------------------------

	def have_factors(self) -> bool:
		if len(self._director.configuration_active.dim_names) == 0:
			return False
		return self._director.configuration_active.dim_names[0] == "Factor 1"

	# ------------------------------------------------------------------------

	def have_grouped_data(self) -> bool:
		return not self._director.grouped_data_active.group_coords.empty

	# ------------------------------------------------------------------------

	def have_individual_data(self) -> bool:
		#
		# Checks if individual data is empty
		#
		return not self._director.individuals_active.ind_vars.empty

	# ------------------------------------------------------------------------

	def have_mds_results(self) -> bool:
		#
		# Check if best_stress is reasonable
		#
		return self._director.configuration_active.best_stress != -1

	# ------------------------------------------------------------------------

	def have_ranks_differences(self) -> bool:
		#
		# Checks if ranks differences dataframe is empty
		#
		return (
			self._director.similarities_active is not None
			and not \
			self._director.similarities_active.differences_of_ranks_as_dataframe.empty
		)

	# ------------------------------------------------------------------------

	def have_reference_points(self) -> bool:
		return self._reference_points_established

	# ------------------------------------------------------------------------

	def have_sample_design(self) -> bool:
		return not self._director.uncertainty_active.sample_design.empty

	# ------------------------------------------------------------------------

	def have_sample_design_frequencies(self) -> bool:
		return not self._director.uncertainty_active.\
			sample_design_frequencies.empty

	# ------------------------------------------------------------------------

	def have_sample_repetitions(self) -> bool:
		return not self._director.uncertainty_active.\
			sample_repetitions.empty

	# ------------------------------------------------------------------------

	def have_sample_solutions(self) -> bool:
		return not self._director.uncertainty_active.sample_solutions.empty

	# ------------------------------------------------------------------------

	def have_scores(self) -> bool:
		return (
			self._director.scores_active is not None
			and not self._director.scores_active.scores.empty
		)

	# ------------------------------------------------------------------------

	def have_segments(self) -> bool:
		return bool(not self._director.rivalry.seg.empty)

	# ------------------------------------------------------------------------

	def have_similarities(self) -> bool:
		#
		# Checks if similarities data is empty
		#
		return (
			self._director.similarities_active is not None
			and len(self._director.similarities_active.similarities) != 0
		)

	# ------------------------------------------------------------------------

	def have_target_configuration(self) -> bool:
		#
		# Checks if dataframe is empty ?????????????untested
		#
		return not self._director.target_active.point_coords.empty

	# ------------------------------------------------------------------------

	def declare_file_type_and_size(
		self,
		file_handle: TextIO,
		file_type: str,
		nreferent: int,
		source: ConfigurationFeature | TargetFeature | None = None
	) -> None:
		"""Writes file type and size information to a file.

		Args:
			file_handle: An open file handle with write permission
			file_type: The type of file (e.g., "Configuration",
				"Lower Triangular")
			nreferent: Number of reference points/items
			source: Source object with ndim and npoint attributes
				(ConfigurationFeature or TargetFeature)
		"""

		file_handle.write(file_type + "\n")

		match file_type:
			case "Configuration":
				if source is None:
					source = self._director.configuration_active
				file_handle.write(
					" " + str(source.ndim) + " " + str(source.npoint) + "\n"
				)
			case "Lower Triangular":
				file_handle.write(str(nreferent) + "\n")
		return

	# ------------------------------------------------------------------------

	def los(self, evaluations: EvaluationsFeature) -> SimilaritiesFeature:
		"""Line of sight analysis to extract similarities from evaluations."""
		line_of_sight = self._initialize_similarities_feature(evaluations)
		df = self._apply_reflection_if_needed(evaluations.evaluations)
		sums_s_star, diffs_d_star = self._calculate_sums_and_diffs(
			df, line_of_sight.nreferent
		)
		ordered = self._create_ranked_data(
			sums_s_star, diffs_d_star, line_of_sight
		)
		best_ranking = self._find_best_ranking(ordered, evaluations)
		self._build_final_similarities(line_of_sight, best_ranking)

		return line_of_sight

	def _initialize_similarities_feature(
		self, evaluations: EvaluationsFeature
	) -> SimilaritiesFeature:
		"""Initialize and configure a SimilaritiesFeature object."""
		from features import SimilaritiesFeature  # noqa: PLC0415

		line_of_sight = SimilaritiesFeature(self._director)
		line_of_sight.nreferent = 0
		line_of_sight.value_type = "dissimilarities"

		# Initialize empty data structures
		line_of_sight.item_names = []
		line_of_sight.item_labels = []
		line_of_sight.similarities = []
		line_of_sight.similarities_as_dict = {}
		line_of_sight.similarities_as_list = []
		line_of_sight.similarities_as_square = []
		line_of_sight.similarities_as_dataframe = pd.DataFrame()
		line_of_sight.sorted_similarities = {}
		line_of_sight.a_item_label = ""
		line_of_sight.b_item_label = ""
		line_of_sight.a_item_name = ""
		line_of_sight.b_item_name = ""

		# Set up dimensions and item data
		df_orig = evaluations.evaluations
		line_of_sight.nreferent = df_orig.shape[1]
		line_of_sight.nitem = line_of_sight.nreferent
		line_of_sight.npoints = line_of_sight.nreferent
		line_of_sight.range_items = range(line_of_sight.nreferent)
		line_of_sight.item_names = df_orig.columns.tolist()
		line_of_sight.range_similarities = range(len(line_of_sight.item_names))

		# Create item labels (first 4 characters)
		for each_item in line_of_sight.range_similarities:
			line_of_sight.item_labels.append(
				line_of_sight.item_names[each_item][0:4]
			)

		return line_of_sight

	def _apply_reflection_if_needed(
		self, df_orig: pd.DataFrame
	) -> pd.DataFrame:
		"""Apply reflection transformation to the data if needed."""
		reflect = "Yes"
		if reflect == "Yes":
			return df_orig.apply(lambda x: x.max() - x)
		return df_orig

	def _calculate_sums_and_diffs(
		self, df: pd.DataFrame, nreferent: int
	) -> tuple[pd.DataFrame, pd.DataFrame]:
		"""Calculate sum and difference matrices for all item pairs."""
		sums_s_star = pd.DataFrame()
		diffs_d_star = pd.DataFrame()
		n_items_less_one = nreferent - 1

		for an_item in range(n_items_less_one):
			to_pts = range(an_item + 1, nreferent)
			for another_item in to_pts:
				new_name = str(
					df.columns[an_item] + "_" + df.columns[another_item]
				)
				sums_s_star[new_name] = (
					df[str(df.columns[an_item])]
					+ df[str(df.columns[another_item])]
				)
				diffs_d_star[new_name] = abs(
					df[str(df.columns[an_item])]
					- df[str(df.columns[another_item])]
				)

		return sums_s_star, diffs_d_star

	def _create_ranked_data(
		self,
		sums_s_star: pd.DataFrame,
		diffs_d_star: pd.DataFrame,
		line_of_sight: SimilaritiesFeature,
	) -> pd.DataFrame:
		"""Create ranked data from sums and differences."""
		n_items_less_one = line_of_sight.nreferent - 1
		line_of_sight.n_pairs = int(
			line_of_sight.nreferent * n_items_less_one / 2
		)
		line_of_sight.range_similarities = range(line_of_sight.n_pairs)

		sumsort_s = sums_s_star.copy()
		diffsort_d = diffs_d_star.copy()

		# Sort columns in each dataframe
		for each_row in line_of_sight.range_similarities:
			a_col = list(sums_s_star[str(sums_s_star.columns[each_row])])
			a_col.sort()
			sumsort_s[str(sums_s_star.columns[each_row])] = a_col

			a_col = list(diffs_d_star[str(diffs_d_star.columns[each_row])])
			a_col.sort(reverse=True)
			diffsort_d[str(diffs_d_star.columns[each_row])] = a_col

		# Combine and create cumulative sums
		combo_b = sumsort_s + diffsort_d
		cum_b_hat = pd.DataFrame()
		for each_pair in line_of_sight.range_similarities:
			cum_b_hat[str(diffs_d_star.columns[each_pair])] = combo_b[
				str(diffs_d_star.columns[each_pair])
			].cumsum(axis=0)

		return cum_b_hat.rank(axis=1, method="average")

	def _find_best_ranking(
		self, ordered: pd.DataFrame, evaluations: EvaluationsFeature
	) -> pd.Series:
		"""Find the best ranking through optimization."""
		# Calculate iteration control parameter (unused but preserved)
		if evaluations.nevaluators < MAXIMUM_NUMBER_OF_EVALUATORS:
			_itcon = 4
		else:
			_itcon = int(evaluations.nevaluators / 150)

		maxadeq = 0
		best_ranking = pd.Series()
		loc_best = 0
		range_rows = range(1, evaluations.nevaluators)

		for each_row in range_rows:
			rho = spearmanr(
				ordered.iloc[each_row], ordered.iloc[each_row - 1]
			)[0]
			unique_vals = ordered.iloc[each_row].nunique()
			n_pairs = len(ordered.columns)
			discrim = (unique_vals - 1) / n_pairs
			dense = (
				evaluations.nevaluators - each_row
			) / evaluations.nevaluators
			adeq = rho * discrim * dense

			if adeq > maxadeq:
				maxadeq = adeq
				best_ranking = ordered.iloc[each_row]
				loc_best = each_row
			elif maxadeq >= dense:
				print("\nMaxadeq value greater than dense value")
			elif (each_row - loc_best) == EXHAUSTED_EVALUATIONS:
				break

		return best_ranking

	def _build_final_similarities(
		self, line_of_sight: SimilaritiesFeature, best_ranking: pd.Series
	) -> None:
		"""Build the final similarities structure from the best ranking."""
		line_of_sight.similarities_as_list = list(best_ranking)

		# Create rows and columns from similarities_as_list
		for each_row in range(line_of_sight.nreferent - 1):
			row = []
			row.append(line_of_sight.similarities_as_list[each_row])
			last_index = each_row
			cols = range(each_row)
			for each_col in cols:
				indexer = last_index + line_of_sight.nreferent - each_col - 2
				last_index = indexer
				row.append(line_of_sight.similarities_as_list[indexer])

			line_of_sight.similarities.append(row)

	# ------------------------------------------------------------------------

	def mds(
		self,
		extract_ndim: int,
		use_metric: bool,  # noqa: FBT001
		similarities: SimilaritiesFeature,
	) -> ConfigurationFeature:
		from features import ConfigurationFeature  # noqa: PLC0415

		configuration = ConfigurationFeature(self._director)
		configuration.dim_names = []
		configuration.dim_labels = []
		nmds = manifold.MDS(
			n_components=extract_ndim,
			metric='precomputed',
			metric_mds=use_metric,
			init='random',
			n_init=10,
			verbose=0,
			normalized_stress="auto",
		)
		npos = nmds.fit_transform(X=similarities.similarities_as_square)
		configuration.ndim = extract_ndim
		configuration.point_coords = pd.DataFrame(npos.tolist())
		configuration.point_coords.set_index(
			[similarities.item_labels], inplace=True
		)
		configuration.range_dims = range(extract_ndim)
		for each_dim in configuration.range_dims:
			dim_num = str(each_dim + 1)
			configuration.dim_names.append("Dimension " + dim_num)
			configuration.dim_labels.append("Dim" + dim_num)
		configuration.point_coords.columns = configuration.dim_names
		configuration.best_stress = nmds.stress_
		configuration.n_comp = extract_ndim

		return configuration

	# ------------------------------------------------------------------------

	def needs_configuration(self, command: str) -> bool:
		if not self.have_active_configuration():
			title = "No Active configuration has been established."
			message = (
				"Open a configuration file or use Models such as MDS, "
				"Factor analysis or "
				"\nPrincipal components to establish one before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# -------------------------------------------------------------------------

	def needs_correlations(self, command: str) -> bool:
		if not self.have_correlations():
			title = "No Correlations have been established."
			message = (
				"Open file of Correlations or Evaluations before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_distances(self, command: str) -> bool:
		if not self.have_distances():
			title = "No Distances have been established."
			message = (
				"Use Associations Distances or Open Configuration file "
				"or use Principal components, Factor analysis, "
				"or Multi-dimensional scaling before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_ranks_distances(self, command: str) -> bool:
		if not self.have_ranks_distances():
			title = "No Ranks of distances have been established."
			message = (
				"Use Associations Ranks distances before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_ranks_similarities(self, command: str) -> bool:
		if not self.have_ranks_similarities():
			title = "No Ranks of similarities have been established."
			message = (
				"Use Associations Ranks similarities before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_evaluations(self, command: str) -> bool:
		if not self.have_evaluations():
			title = "No Evaluations have been established."
			message = (
				"Use File Evaluations to open an Evaluations file "
				"before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_grouped_data(self, command: str) -> bool:
		if not self.have_grouped_data():
			title = "No Grouped data has been established."
			message = (
				"Open Grouped data file or use Associations Grouped data "
				"before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_individual_data(self, command: str) -> bool:
		if not self.have_individual_data():
			title = "No Individual data has been established."
			message = (
				"Open Individual data file or use Associations Individual "
				"data before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_ranks_differences(self, command: str) -> bool:
		if not self.have_ranks_differences():
			title = "No ranks differences have been established."
			message = (
				f"Use Associations Ranks differences before using {command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_reference_points(self, command: str) -> bool:
		if not self.have_reference_points():
			title = "No reference points have been established."
			message = f"Establish Reference points before {command}."
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_sample_design(self, command: str) -> bool:
		if not self.have_sample_design():
			title = "No Sample design has been established."
			message = (
				"Open a Sample design file or use Respondents Sample "
				"designer to establish one before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_sample_design_frequencies(self, command: str) -> bool:
		if not self.have_sample_design_frequencies():
			title = "No Sample design frequencies have been established."
			message = (
				"Open a Sample design frequencies file or use "
				"Respondents Sample "
				f"designer to establish one before using {command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_sample_repetitions(self, command: str) -> bool:
		if not self.have_sample_repetitions():
			title = "No Sample repetitions have been established."
			message = (
				"Open a Sample repetitions file or use Respondents "
				"Generate repetitions to establish one before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_sample_solutions(self, command: str) -> bool:
		if not self.have_sample_solutions():
			title = "No Sample solutions have been established."
			message = (
				"Open a Sample solutions file or use Model Uncertainty"
				" to establish one before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_scores(self, command: str) -> bool:
		if not self.have_scores():
			title = "No scores have been established."
			message = (
				"Open scores or use Models such as MDS, Factor analysis or "
				"\nPrincipal components to establish scores before using "
				f"{command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_similarities(self, command: str) -> bool:
		if not self.have_similarities():
			title = "No similarities have been established."
			message = (
				"Open Similarities or use Line of Sight before"
				f" using {command}."
			)
			raise DependencyError(title, message)

		return False

	# ------------------------------------------------------------------------

	def needs_target(self, command: str) -> bool:
		if not self.have_target_configuration():
			title = "No Target configuration has been established."
			message = (
				f"Open a target file to establish one before using {command}."
			)
			raise DependencyError(title, message)

		return False

		# --------------------------------------------------------------------

	def print_display_settings(self) -> None:
		print("   Display settings:")
		print(
			"\tPercent of axis maxima added to keep points from "
			f"falling on edge of plots: "
			f"{self._director.common.axis_extra * 100: 3.1f}%"
		)
		print(
			"\tPercent of axis maxima used to displace labelling "
			"off point to improve visibility: "
			f"{self._director.common.displacement * 100: 3.1f}%"
		)
		print(
			f"\tSize in points of the dots representing people in plots: "
			f"{self._director.common.point_size}"
		)
		print(" ")
		return

		# --------------------------------------------------------------------

	def print_established_elements(self) -> None:
		print("   Established elements:")
		print(
			"\t Alike coordinates: ", self._director.common.have_alike_coords()
		)
		print(
			"\t Configuration: ",
			self._director.common.have_active_configuration(),
		)
		# print("\t Bisector: ", self._director.common.have_bisector_info())
		print("\t Clusters: ", self._director.common.have_clusters())
		print("\t Correlations: ", self._director.common.have_correlations())
		print("\t Distances: ", self._director.common.have_distances())
		print(
			"\t Difference of ranks: ",
			self._director.common.have_ranks_differences(),
		)
		print("\t Evaluations: ", self._director.common.have_evaluations())
		print("\t Factors: ", self._director.common.have_factors())
		print("\t Grouped data: ", self._director.common.have_grouped_data())
		print(
			"\t Individual data: ",
			self._director.common.have_individual_data(),
		)
		print("\t MDS results: ", self._director.common.have_mds_results())
		print(
			"\t Reference_points: ",
			self._director.common.have_reference_points(),
		)
		print(
			"\t Sample design: ", self._director.common.have_sample_design()
		)
		print(
			"\t Sample repetitions: ",
			self._director.common.have_sample_repetitions(),
		)
		print("\t Scores: ", self._director.common.have_scores())
		print("\t Segments: ", self._director.common.have_segments())
		print("\t Similarities: ", self._director.common.have_similarities())
		print(
			"\t Target configuration: ",
			self._director.common.have_target_configuration(),
		)
		print(
			"\t Uncertainty solutions: ",
			self._director.common.have_sample_solutions(),
		)
		print(
			"\t Verbosity setting: ",
			self._director.include_explanation_when_verbosity_last_set_to_verbose(),
		)
		print(" ")
		return

		# --------------------------------------------------------------------

	def print_layout_options_settings(self) -> None:
		print("   Layout options settings:")
		print(
			"\tMaximum number of columns per page: "
			f"{self._director.common.max_cols}"
		)
		print(
			"\tField width used to display numbers: "
			f"{self._director.common.width}"
		)
		print(
			"\tNumber of decimal places used to display numbers: "
			f"{self._director.common.decimals}"
		)
		print(" ")
		return

	# ------------------------------------------------------------------------

	@staticmethod
	def print_lower_triangle(
		decimals: int,
		labels: list[str],
		names: list[str],
		nelements: int,
		values: list[list[float]],
		width: int,
	) -> None:
		"""Print values in lower triangular matrix format.

		This method prints a lower triangular matrix with row/column labels
		and item names. Used by commands to display correlations, similarities,
		dissimilarities, and distances.

		Args:
			decimals: Number of decimal places for values
			labels: Short labels (up to 4 chars) for items
			names: Full names for items
			nelements: Number of items/points in the matrix
			values: Lower triangular matrix values as list of lists
			width: Field width for formatting numbers
		"""
		if len(labels) == 0 or len(names) == 0 or len(values) == 0 \
			or nelements <= 0:
			return

		label_indent = "  "
		max_label_width = max(len(label) for label in labels)
		Spaces._print_items_and_column_headers(labels, names, width)

		# Print first row (just the label with diagonal "----")
		diagonal_placeholder = "----".rjust(width)
		first_row = (
			f"{label_indent}{labels[0]:<{max_label_width + 1}}"
			f"{diagonal_placeholder}"
		)
		print(first_row)

		# Print remaining rows with values and diagonal "----"
		for row_idx in range(1, nelements):
			row_values = values[row_idx - 1]
			formatted_values = "".join(
				f"{value:{width}.{decimals}f}" for value in row_values
			)
			diagonal_placeholder = "----".rjust(width)
			row_output = (
				f"{label_indent}{labels[row_idx]:<{max_label_width + 1}}"
				f"{formatted_values}{diagonal_placeholder}"
			)
			print(row_output)

		return

	# ------------------------------------------------------------------------

	@staticmethod
	def print_full_square_nonsymmetric(
		decimals_above: int,
		decimals_below: int,
		labels: list[str],
		names: list[str],
		values: np.ndarray,
		width: int,
	) -> None:
		"""Print all of a square matrix whose two halves differ.

		Use print_lower_triangle when the matrix is symmetric. Labels and
		column headers have the same layout as in print_lower_triangle.

		Args:
			decimals_above: Number of decimal places above the diagonal
			decimals_below: Number of decimal places below the diagonal
			labels: Short labels (up to 4 chars) for items
			names: Full names for items
			values: Square matrix of values; its diagonal is not shown
			width: Field width for formatting numbers
		"""
		if len(labels) == 0 or len(names) == 0 or len(values) == 0:
			return

		max_label_width = max(len(label) for label in labels)
		Spaces._print_items_and_column_headers(labels, names, width)

		for each_row, label in enumerate(labels):
			formatted_values = ""
			for each_column, value in enumerate(values[each_row]):
				if each_row == each_column:
					formatted_values += "----".rjust(width)
					continue
				decimals = (
					decimals_above if each_column > each_row
					else decimals_below
				)
				formatted_values += f"{value:{width}.{decimals}f}"
			print(f"  {label:<{max_label_width + 1}}{formatted_values}")

		return

	# ------------------------------------------------------------------------

	@staticmethod
	def _print_items_and_column_headers(
		labels: list[str], names: list[str], width: int
	) -> None:
		"""Print the items, then the column headers of a printed matrix."""
		for label, name in zip(labels, names, strict=True):
			print(f"\t\t{label}\t{name}")

		# Align headers with the data: indent of 2 spaces, then the widest
		# label, then 1 space
		max_label_width = max(len(label) for label in labels)
		header_line = "".join(f"{label:>{width}}" for label in labels)
		print(f"\n{' ' * (max_label_width + 3)}{header_line}")
		return

		# --------------------------------------------------------------------

	def print_plane_settings(self) -> None:
		print("    Plane settings:")
		print(
			f"\tHorizontal axis will be defined by: "
			f"{self._director.configuration_active.hor_axis_name}"
		)
		print(
			f"\tVertical axis will be defined by: "
			f"{self._director.configuration_active.vert_axis_name}"
		)
		print(" ")
		return

		# --------------------------------------------------------------------

	def print_plot_settings(self) -> None:
		print("    Plot settings:")
		print(
			"\tShow bisector if available:  "
			f"{self._director.common.show_bisector}"
		)
		print(
			"\tShow connector if available: "
			f"{self._director.common.show_connector}"
		)
		print(
			"\tShow reference points if available: "
			f"{self._director.common.show_reference_points}"
		)
		print(
			"\tIn Joint plots show just reference points: "
			f"{self._director.common.show_just_reference_points}"
		)
		print(" ")
		return

	# ------------------------------------------------------------------------

	def print_segment_sizing_settings(self) -> None:
		print("    Percent of connector used to define segments:")
		print(
			"\tBattleground: "
			f"{self._director.common.battleground_size * 100: 3.0f}"
		)
		print(
			"\tCore: "
			f"{self._director.common.core_tolerance * 100: 3.0f}"
		)
		print(" ")
		return

	#  ------------------------------------------------------------------------

	def print_sample_solutions(self) -> None:
		uncertainty_active = self._director.uncertainty_active
		point_labels = uncertainty_active.point_labels
		point_names = uncertainty_active.point_names
		npoint = uncertainty_active.npoints

		points = range(npoint)
		print("\nSample solutions points\n")
		for each_point in points:
			print(f"\t{point_labels[each_point]}, {point_names[each_point]}")
		print("\nStress for each solution\n")
		print(uncertainty_active.solutions_stress_df.to_string(index=False))
		print("\nCoordinates for all points for all solutions\n")
		print(uncertainty_active.sample_solutions)
		return

	# ------------------------------------------------------------------------

	def read_sample_design_file_check_for_errors(
		self, file_name: str, uncertainty_active: object
	) -> None:
		"""Read sample design file (stub implementation)."""

	# ------------------------------------------------------------------------

	def read_sample_repetitions_file_check_for_errors(
		self, file_name: str, uncertainty_active: object
	) -> None:
		"""Read sample repetitions file (stub implementation)."""

	# ------------------------------------------------------------------------

	def print_vector_sizing_settings(self) -> None:
		print("    Vector sizing settings:")
		print(
			f"\tVector head size in inches: "
			f"{self._director.common.vector_head_width}"
		)
		print(
			f"\tVector thickness in inches: "
			f"{self._director.common.vector_width}"
		)
		print(" ")
		return

	# ------------------------------------------------------------------------

	def print_presentation_layer_settings(self) -> None:
		print("    Presentation layer settings:")
		print(
			f"\tPresentation layer: "
			f"{self._director.common.presentation_layer}"
		)
		print(" ")
		return

	# ------------------------------------------------------------------------

	def print_restoration_summary(
		self, cmd_state: CommandState, *, is_undo: bool = False
	) -> None:
		"""Print summary of what features are being undone or restored.

		Args:
			cmd_state: The CommandState containing restoration information
			is_undo: True for Undo (use "Undoing"), False for Redo
			(use "Restoring")
		"""
		restored_types = list(cmd_state.state_snapshot.keys())

		if not restored_types:
			action = "undo" if is_undo else "restore"
			print(f"\n\tNo features to {action}")
			return

		# Create feature names list with proper formatting
		feature_names = []
		for feature_type in restored_types:
			if feature_type == "settings":
				feature_names.append(
					self.format_settings_name(cmd_state.command_name)
				)
			else:
				feature_names.append(feature_type)

		# Format the output with appropriate verb
		action_verb = "Undoing" if is_undo else "Restoring"
		if len(feature_names) == 1:
			print(f"\n\t{action_verb} {feature_names[0]}")
		else:
			features_str = ", ".join(feature_names)
			print(f"\n\t{action_verb} {features_str}")

	# ------------------------------------------------------------------------

	def format_settings_name(self, command_name: str) -> str:
		"""Format settings name with detail about which type.

		Args:
			command_name: The settings command name

		Returns:
			Formatted settings name string
		"""
		settings_map = {
			"segment": "settings (segment sizing)",
			"vector": "settings (vector sizing)",
			"display": "settings (display sizing)",
			"plane": "settings (plane)",
			"plot": "settings (plot)",
			"layout": "settings (layout)",
			"presentation": "settings (presentation layer)",
		}

		for key, value in settings_map.items():
			if key in command_name:
				return value
		return "settings"

	# ------------------------------------------------------------------------

	def read_lower_triangular_matrix_initialize_variables(self) -> None:
		self.unexpected_eof_lower_triangular_error_title = (
			"Unexpected End of File"
		)
		self.unexpected_eof_lower_triangular_error_message = (
			"Review file name and contents"
		)
		self.problem_reading_lower_triangular_error_title = (
			"Problem reading lower triangular file."
		)
		self.problem_reading_lower_triangular_error_message = (
			"Review file name and contents"
		)
		self.unexpected_input_lower_triangular_error_title = (
			"Unexpected input in lower triangular file."
		)
		self.unexpected_input_lower_triangular_error_message = (
			"Review file name and contents"
		)

	# ------------------------------------------------------------------------

	def read_lower_triangular_matrix[
		MatrixType: (SimilaritiesFeature, CorrelationsFeature)
	](
		self,
		file_name: str,
		feature_class: type[MatrixType],
		*,
		value_type: str = "similarities",
	) -> MatrixType:
		"""read lower triangular function - this function is used
		to read information stored in lower triangular form such
		as similarities, distances and correlations.

		feature_class is the feature to build (SimilaritiesFeature or
		CorrelationsFeature). value_type ("similarities" or
		"dissimilarities") applies only to SimilaritiesFeature.
		"""
		from features import SimilaritiesFeature  # noqa: PLC0415

		# Note:
		# Within read_lower_triangular the elements of the matrix are
		#  considered
		# values regardless of whether the calling routine called them
		# correlations, similarities or even dissimilarities.
		# Analogously within this function it refers to labels and names
		# rather than item_labels and item_names.
		# And lastly it uses nelements??????? rather than self.range_points.
		# self.range_points refers specifically
		# to the active configuration.
		self.read_lower_triangular_matrix_initialize_variables()
		try:
			with Path(file_name).open() as file_handle:
				nreferent = self.read_lower_triangle_size(file_handle)
				item_labels, item_names = self.read_lower_triangle_dictionary(
					file_handle, nreferent
				)
				values = self.read_lower_triangle_values(
					file_handle, nreferent
				)

		except EOFError:
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.unexpected_eof_lower_triangular_error_title,
				self.unexpected_eof_lower_triangular_error_message,
			) from None
		except OSError:
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.problem_reading_lower_triangular_error_title,
				self.problem_reading_lower_triangular_error_message,
			) from None
		except ValueError:
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.unexpected_input_lower_triangular_error_title,
				self.unexpected_input_lower_triangular_error_message,
			) from None

		destination = feature_class(self._director)
		if isinstance(destination, SimilaritiesFeature):
			destination.similarities = values
			destination.value_type = value_type
		else:
			destination.correlations = values

		destination.nreferent = nreferent
		destination.nitem = destination.nreferent
		destination.npoints = destination.nreferent
		destination.item_labels = item_labels
		destination.item_names = item_names

		return destination

	# ------------------------------------------------------------------------

	def read_lower_triangle_size_initialize_variables(self) -> None:
		self.missing_info_lower_triangle_error_title = "Empty file"
		self.missing_info_lower_triangle_error_message = (
			"Review file name and contents"
		)
		self.not_lower_triangular_error_title = "File is not lower triangular"
		self.not_lower_triangular_error_message = (
			"Review file name and contents. Should be lower triangular"
		)
		self.size_info_lower_triangular_error_title = (
			"Problem reading size of lower triangular matrix."
		)
		self.size_info_lower_triangular_error_message = (
			"Should contain the number of stimuli."
		)
		self.unreasonable_number_of_stimuli_error_title = (
			"Problem reading number of stimuli."
		)
		self.unreasonable_number_of_stimuli_error_message = (
			"Should be greater than 0."
		)

	# ------------------------------------------------------------------------

	def read_lower_triangle_size(self, file_handle: TextIO) -> int:
		self.read_lower_triangle_size_initialize_variables()

		line = file_handle.readline()
		flower = line.lower()
		file_type = flower.strip()
		if len(file_type) == 0:
			self.event_driven_automatic_restoration()
			raise MissingInformationError(
				self.missing_info_lower_triangle_error_title,
				self.missing_info_lower_triangle_error_message,
			)

		if file_type.lower().strip() != "lower triangular":
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.not_lower_triangular_error_title,
				self.not_lower_triangular_error_message,
			)

		nite = file_handle.readline().strip("\n")
		if len(nite) == 0:
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.size_info_lower_triangular_error_title,
				self.size_info_lower_triangular_error_message,
			)

		nreferent = int(nite)
		if nreferent < 1:
			self.event_driven_automatic_restoration()
			raise SpacesError(
				self.unreasonable_number_of_stimuli_error_title,
				self.unreasonable_number_of_stimuli_error_message,
			)

		return nreferent

	# ------------------------------------------------------------------------

	def read_lower_triangle_dictionary_initialize_variables(self) -> None:
		self.dict_problem_lower_triangle_error_title = (
			"Problem reading labels and names of stimuli"
		)
		self.dict_problem_lower_triangle_error_message = (
			"Review file name and contents"
		)

	# ------------------------------------------------------------------------

	def read_lower_triangle_dictionary(
		self, file_handle: TextIO, nreferent: int
	) -> tuple[list[str], list[str]]:
		item_labels: list = []
		item_names: list = []
		docs: list = []
		range_items = range(nreferent)
		for each_item in range_items:
			it = file_handle.readline()
			if len(it) == 0:
				self.event_driven_automatic_restoration()
				raise SpacesError(
					self.dict_problem_lower_triangle_error_title,
					self.dict_problem_lower_triangle_error_message,
				)

			it = it.rstrip()
			docs.append(it)
			its = docs[each_item].split(";")
			item_labels.append(its[0])
			item_names.append(its[1])

		# labs =[item_labels[each_item] for each_item in range_items]

		return item_labels, item_names

	# ------------------------------------------------------------------------

	def read_lower_triangle_values_initialize_variables(self) -> None:
		self.problematic_values_in_lower_triangle_error_title = (
			"Problem reading values in lower triangular matrix."
		)
		self.problematic_values_in_lower_triangle_error_message = (
			"Review file name and contents"
		)

	# ------------------------------------------------------------------------

	def read_lower_triangle_values(
		self, file_handle: TextIO, nreferent: int
	) -> list[list[float]]:
		self.read_lower_triangle_values_initialize_variables()

		values: list[list[float]] = []
		one_less = nreferent - 1
		nitems = range(one_less)
		#
		for each_item in nitems: # noqa: B007
			aitem = file_handle.readline()
			aitem = aitem.rstrip()
			if len(aitem) == 0:
				self.event_driven_automatic_restoration()
				raise SpacesError(
					self.problematic_values_in_lower_triangle_error_title,
					self.problematic_values_in_lower_triangle_error_message,
				)

			item: list[str] = aitem.split()
			item_as_floats: list[float] = [float(x) for x in item]
			values.append(item_as_floats)
		return values

	# ------------------------------------------------------------------------

	def set_column_and_row_headers(
		self,
		table_widget: QTableWidget,
		column_header: list[str],
		row_header: list[str],
	) -> None:
		#
		if len(column_header) == 0:
			table_widget.horizontalHeader().hide()
		else:
			table_widget.setHorizontalHeaderLabels(column_header)
			table_widget.horizontalHeader().setStyleSheet(
				f"QHeaderView::section"
				f"{{ background-color: {self._director.column_header_color} }}"
			)
		if len(row_header) == 0:
			table_widget.verticalHeader().hide()
		else:
			table_widget.setVerticalHeaderLabels(row_header)
			table_widget.verticalHeader().setStyleSheet(
				f"QHeaderView::section"
				f"{{ background-color: {self._director.row_header_color} }}"
			)
		return

	# ------------------------------------------------------------------------

	@staticmethod
	def fill_table_with_formatted_data(
		table_widget: QTableWidget,
		data: pd.DataFrame,
		format_spec: str | list[str],
	) -> None:
		"""Fill a table widget with formatted data from a DataFrame"""
		use_column_specific_formats = isinstance(format_spec, list)

		for row in range(data.shape[0]):
			for col in range(data.shape[1]):
				Spaces._fill_single_cell(
					table_widget, data, row, col, format_spec,
					use_column_specific_formats=use_column_specific_formats
				)

	@staticmethod
	def _fill_single_cell(
		table_widget: QTableWidget,
		data: pd.DataFrame,
		row: int,
		col: int,
		format_spec: str | list[str],
		*,
		use_column_specific_formats: bool,
	) -> None:
		"""Fill a single cell with formatted data"""
		try:
			value = data.iloc[row, col]
			column_format = Spaces._get_column_format(
				format_spec, col,
				use_column_specific_formats=use_column_specific_formats
			)
			formatted_value = Spaces._format_cell_value(value, column_format)
			item = QTableWidgetItem(formatted_value)
			Spaces._set_cell_alignment(item, column_format)
			table_widget.setItem(row, col, item)
		except (ValueError, TypeError) as e:
			Spaces._handle_cell_format_error(
				table_widget, row, col, e, value, column_format, format_spec
			)

	@staticmethod
	def _get_column_format(
		format_spec: str | list[str],
		col: int,
		*,
		use_column_specific_formats: bool,
	) -> str:
		"""Get the format string for a specific column"""
		if use_column_specific_formats and col < len(format_spec):
			return format_spec[col]
		# If format_spec is a list, return first element as default
		if isinstance(format_spec, list):
			return format_spec[0] if format_spec else ""
		return format_spec

	@staticmethod
	def _format_cell_value(value: str | float, column_format: str) \
		-> str:
		"""Format a single cell value according to the column format"""
		if column_format == "d":
			if isinstance(value, (int, float)):
				return str(int(value))
			return str(value)
		if column_format == "s":
			return str(value)
		if isinstance(value, (int, float)):
			return f"{value:{column_format}}"
		return str(value)

	@staticmethod
	def _set_cell_alignment(
		item: QTableWidgetItem, column_format: str
	) -> None:
		"""Set the alignment for a table widget item based on format"""
		if column_format == "s":
			alignment = (
#				QtCore.AlignLeft |
				QtCore.Qt.AlignmentFlag.AlignLeft |
				QtCore.Qt.AlignmentFlag.AlignVCenter)
		else:
			alignment = (QtCore.Qt.AlignmentFlag.AlignCenter |
				QtCore.Qt.AlignmentFlag.AlignVCenter)
		item.setTextAlignment(alignment)

	@staticmethod
	def _handle_cell_format_error(
		table_widget: QTableWidget,
		row: int,
		col: int,
		error: Exception,
		value: object,
		column_format: str,
		format_spec: str | list[str],
	) -> None:
		"""Handle errors that occur when formatting cell values"""
		print(f"Error formatting cell ({row}, {col}): {error!s}")
		print(f"Value: {value}, Column format: {column_format},"
			f"\n\tFormat spec: {format_spec}")
		table_widget.setItem(row, col, QTableWidgetItem("Error"))

	# ------------------------------------------------------------------------

	def write_a_label_for_each_point(
		self,
		file_handle: TextIO,
		nreferent: int,
		item_labels: list[str],
		item_names: list[str],
	) -> None:
		for each_item in range(nreferent):
			file_handle.write(
				f"{item_labels[each_item]};{item_names[each_item]}"
			)
			if each_item != nreferent - 1:
				file_handle.write("\n")
		return

	# ------------------------------------------------------------------------

	def write_data_as_lower_triangle(
		self,
		file_handle: TextIO,
		data_as_list: list[float],
		nreferent: int,
		width: int,
		decimals: int,
	) -> None:
		start: int = 0
		for each_item in range(nreferent):
			for each_datum_in_row in range(each_item):
				value = f"{data_as_list[start]:{width}.{decimals}f}"
				file_handle.write(value)
				if each_datum_in_row != each_item - 1:
					file_handle.write(" ")
				start = start + 1
			file_handle.write("\n")
		return

	# ------------------------------------------------------------------------

	def write_configuration_type_file(
		self, file_name: str, source: ConfigurationFeature | TargetFeature
	) -> None:
		"""Write a configuration-type file (configuration or target).

		Args:
			file_name: Path to the output file
			source: ConfigurationFeature or TargetFeature with attributes
				(ndim, npoint, dim_labels, dim_names, point_labels,
				point_names, range_dims, range_points, point_coords)
		"""
		file_type: str = "Configuration"
		with Path(file_name).open("w") as file_handle:
			file_handle.write(file_type + "\n")
			file_handle.write(
				" " + str(source.ndim) +
				" " + str(source.npoint) + "\n"
			)
			lines = [
				f"{source.dim_labels[each_dim]};"
				f"{source.dim_names[each_dim].strip()}\n"
				for each_dim in source.range_dims
			]
			file_handle.write("".join(lines))
			lines = [
				f"{source.point_labels[each_point]};"
				f"{source.point_names[each_point]}\n"
				for each_point in source.range_points
			]
			file_handle.write("".join(lines))
			lines = [
				" ".join(
					str(source.point_coords.iloc[each_point].iloc[each_dim]) \
						+ " "
					for each_dim in source.range_dims
				) + "\n"
				for each_point in source.range_points
			]
			file_handle.write("".join(lines))
		return

	# ------------------------------------------------------------------------

	def point_solutions_extrema(
		self, focal_point: int
	) -> tuple[float, float, float, float]:
		"""Return extrema for x and y coordinates of a focal point.

		Args:
			focal_point: The index of a point in the solutions

		Returns:
			tuple[float, float, float, float]: x_max, x_min, y_max, y_min
		"""
		uncertainty_active = self._director.uncertainty_active
		sample_solutions = uncertainty_active.sample_solutions
		npoint = uncertainty_active.npoints

		# Get all coordinates for the focal point across all solutions
		# The solutions data is organized where each row is one point's
		# coordinates in one solution, so we need every npoint-th row starting
		# from focal_point
		focal_point_data = sample_solutions.iloc[focal_point::npoint]

		# Extract x and y coordinates
		x_coords = focal_point_data.iloc[:, 0]  # First dimension (x)
		y_coords = focal_point_data.iloc[:, 1]  # Second dimension (y)

		# Calculate extrema, preserving floating point precision
		x_max = float(x_coords.max())
		x_min = float(x_coords.min())
		y_max = float(y_coords.max())
		y_min = float(y_coords.min())

		return x_max, x_min, y_max, y_min

	# ------------------------------------------------------------------------

	def solutions_means(self, focal_point: int) -> tuple[float, float]:
		"""Return means of each coordinate for focal point across solutions.

		Args:
			focal_point: The index of a focal point in the solutions

		Returns:
			tuple[float, float]: Mean x coordinate, mean y coordinate as floats
		"""
		uncertainty_active = self._director.uncertainty_active
		sample_solutions = uncertainty_active.sample_solutions
		npoint = uncertainty_active.npoints

		# Get all coordinates for the focal point across all solutions
		# The solutions data is organized where each row is one point's
		# coordinates in one solution, so we need every npoint-th row starting
		# from focal_point
		focal_point_data = sample_solutions.iloc[focal_point::npoint]

		# Extract x and y coordinates
		x_coords = focal_point_data.iloc[:, 0]  # First dimension (x)
		y_coords = focal_point_data.iloc[:, 1]  # Second dimension (y)

		# Calculate means, preserving floating point precision
		x_mean = float(x_coords.mean())
		y_mean = float(y_coords.mean())

		return x_mean, y_mean

	# ------------------------------------------------------------------------

	def largest_uncertainty(self, focal_point: int) -> float:
		"""Return largest difference between extrema and mean for focal point.

		Args:
			focal_point: The index of a focal point in the solutions

		Returns:
			float: The largest difference between any extremum and its mean
		"""
		# Get extrema and means for the focal point
		x_max, x_min, y_max, y_min = self.point_solutions_extrema(focal_point)
		x_mean, y_mean = self.solutions_means(focal_point)

		# Return the single largest difference among all four possibilities
		return max(
			abs(x_max - x_mean),
			abs(x_min - x_mean),
			abs(y_max - y_mean),
			abs(y_min - y_mean),
		)

	# ------------------------------------------------------------------------

	def write_lower_triangle_initialize_variables(self) -> None:
		self.file_exists_lower_triangle_error_title = "File exists"
		self.file_exists_lower_triangle_error_message = (
			"File already exists\n"
			"Choose a different file name or delete the existing file."
		)

	# ------------------------------------------------------------------------

	def write_lower_triangle(
		self,
		file_name: str,
		data_as_list: list[float],
		nreferent: int,
		item_labels: list[str],
		item_names: list[str],
		width: int,
		decimals: int,
	) -> None:
		# last two positional arguments had been message and feedback

		self.write_lower_triangle_initialize_variables()

		file_type: str = "Lower Triangular"
		try:
			with Path(file_name).open("w") as file_handle:
				self.declare_file_type_and_size(
					file_handle, file_type, nreferent
				)
				self.write_a_label_for_each_point(
					file_handle, nreferent, item_labels, item_names
				)
				self.write_data_as_lower_triangle(
					file_handle, data_as_list, nreferent, width, decimals
				)
		except SpacesError as exc:
			raise SpacesError(
				self.file_exists_lower_triangle_error_title,
				self.file_exists_lower_triangle_error_message,
			) from exc
		return

	# ------------------------------------------------------------------------

	def get_components_to_extract_from_user_initialize_variables(
		self, title: str
	) -> tuple[str, str]:
		"""Initialize variables for the component extraction dialog."""
		zero_components_error_title = title
		zero_components_error_message = "Need number of components."
		return zero_components_error_title, zero_components_error_message

	# ------------------------------------------------------------------------

	def get_components_to_extract_from_user(
		self,
		title: str,
		label: str,
		min_allowed: int,
		max_allowed: int,
		an_integer: bool,  # noqa: FBT001
		default: int,
	) -> int:
		"""Get number of components to extract from user via dialog."""


		(
			zero_components_error_title,
			zero_components_error_message,
		) = self.\
			get_components_to_extract_from_user_initialize_variables(title)

		ext_comp_dialog = SetValueDialog(
			title, label, min_allowed, max_allowed, an_integer, default
		)
		result = ext_comp_dialog.exec()
		if result == QDialog.DialogCode.Accepted:
			ext_comp = int(ext_comp_dialog.getValue())
		else:
			raise SpacesError(
				zero_components_error_title, zero_components_error_message
			)

		if ext_comp == 0:
			raise SpacesError(
				zero_components_error_title, zero_components_error_message
			)

		return ext_comp

	# ------------------------------------------------------------------------

	def get_command_parameters(
		self,
		command_name: str,
		*,
		getter_overrides: Mapping[str, Mapping[str, object]] | None = None,
		**kwargs: object,
	) -> dict[str, Any]:
		"""Get command parameters from script or interactive dialogs.

		This helper function consolidates the repetitive pattern of checking
		whether we're executing from a script and either retrieving script
		parameters or calling interactive dialogs to get parameter values.

		Args:
			command_name: Name of the command (e.g., "Evaluations", "Rotate")
			getter_overrides: Per-parameter dialog settings that replace
				those in command_dict for this call only, for values known
				only at run time (e.g., {"n_clusters": {"max_val": 9}})
			**kwargs: Optional keyword arguments for parameters passed from
				execute method (e.g., value_type="Similarities")

		Returns:
			Dictionary of parameter_name -> value

		Raises:
			SpacesError: If a required script parameter is missing or if
				interactive getter metadata is incomplete

		Example:
			# Simple command:
			params = self.common.get_command_parameters("Evaluations")
			file_name = params["file_name"]

			# With execute parameter:
			params = self.common.get_command_parameters(
				"Similarities", value_type=value_type
			)
			file_name = params["file_name"]
			value_type = params["value_type"]
		"""
		from dictionaries import command_dict  # noqa: PLC0415

		# Get metadata from command_dict
		cmd_info = command_dict.get(command_name, {})
		expected_params = cmd_info.get("script_parameters", [])

		if self._director.executing_script:
			# Get from script parameters
			return self._get_script_parameters(
				command_name, cmd_info, expected_params, kwargs
			)
		# else:
		# Get from interactive dialogs using metadata
		if getter_overrides:
			cmd_info = self._apply_getter_overrides(
				cmd_info, getter_overrides)
		return self._get_interactive_parameters(
			command_name, cmd_info, expected_params, kwargs
		)

	# ------------

	@staticmethod
	def _apply_getter_overrides(
		cmd_info: Mapping[str, Any],
		getter_overrides: Mapping[str, Mapping[str, object]],
	) -> dict[str, Any]:
		"""Return a copy of cmd_info with getter settings overridden.

		command_dict itself is never modified.
		"""
		getters = dict(cmd_info.get("interactive_getters", {}))
		for each_param, each_override in getter_overrides.items():
			getters[each_param] = {
				**getters.get(each_param, {}), **each_override}
		return {**cmd_info, "interactive_getters": getters}

	# ------------------------------------------------------------------------

	def _get_script_parameters(
		self,
		command_name: str,
		cmd_info: Mapping[str, Any],
		expected_params: list[str],
		kwargs: dict[str, Any]
	) -> dict[str, Any]:
		"""Extract parameters from script execution context.

		Args:
			command_name: Name of the command being executed
			cmd_info: Command metadata from command_dict
			expected_params: List of expected parameter names
			kwargs: Parameters passed from execute method

		Returns:
			Dictionary of parameter_name -> value

		Raises:
			SpacesError: If required parameter missing or invalid
		"""
		params = {}
		interactive_getters = cmd_info.get("interactive_getters", {})
		parameter_aliases = cmd_info.get("parameter_aliases", {})

		for param_name in expected_params:
			# First check if parameter was passed via kwargs from execute
			if param_name in kwargs:
				param_value = self._convert_option_to_value(
					kwargs[param_name], param_name, interactive_getters
				)
				params[param_name] = param_value
				continue

			# Get parameter from script, checking aliases if needed
			script_param_name = self._find_parameter_alias(
				param_name, parameter_aliases, command_name
			)
			if self._director.script_parameters is None:
				title = f"{command_name} parameter error"
				message = "Script parameters not set during script execution"
				raise SpacesError(title, message)
			param_value = self._director.script_parameters[script_param_name]

			# Process the parameter value (conversions, etc.)
			param_value = self._process_script_parameter_value(
				param_value, param_name, command_name, interactive_getters
			)
			params[param_name] = param_value

		return params

	# ------------

	def _convert_option_to_value(
		self,
		param_value: object,
		param_name: str,
		interactive_getters: dict[str, Any]
	) -> object:
		"""Convert dialog option to its corresponding value if applicable.

		Args:
			param_value: The parameter value (possibly an option string)
			param_name: Name of the parameter
			interactive_getters: Getter metadata dictionary

		Returns:
			Converted value or original value if no conversion needed
		"""
		getter_info = interactive_getters.get(param_name, {})
		if getter_info.get("getter_type") == "chose_option_dialog":
			values = getter_info.get("values")
			if values:
				options = getter_info.get("options", [])
				if param_value in options:
					option_index = options.index(param_value)
					return values[option_index]
		return param_value

	# ------------

	def _find_parameter_alias(
		self,
		param_name: str,
		parameter_aliases: dict[str, str],
		command_name: str
	) -> str:
		"""Find parameter name or its alias in script parameters.

		Args:
			param_name: The full parameter name to find
			parameter_aliases: Dictionary of alias -> full_name mappings
			command_name: Name of the command (for error messages)

		Returns:
			The parameter name or alias name to use for script lookup

		Raises:
			SpacesError: If parameter not found directly or via alias
		"""
		if self._director.script_parameters is None:
			title = f"{command_name} parameter error"
			message = "Script parameters not set during script execution"
			raise SpacesError(title, message)

		if param_name in self._director.script_parameters:
			return param_name

		# Check if there's an alias for this parameter
		for alias, full_name in parameter_aliases.items():
			if (full_name == param_name and
					alias in self._director.script_parameters):
				return alias

		# Required parameter missing from script
		title = f"{command_name} script parameter error"
		message = f"Missing required parameter: {param_name}"
		raise SpacesError(title, message)

	# ------------

	def _process_script_parameter_value(
		self,
		param_value: object,
		param_name: str,
		command_name: str,
		interactive_getters: dict[str, Any]
	) -> object:
		"""Process a script parameter value with any needed conversions.

		Args:
			param_value: The raw parameter value from script
			param_name: Name of the parameter
			command_name: Name of the command (for error messages)
			interactive_getters: Getter metadata dictionary

		Returns:
			Processed parameter value
		"""
		getter_info = interactive_getters.get(param_name, {})

		# Convert focal item name to index if needed
		if getter_info.get("getter_type") == "focal_item_dialog":
			param_value = self._convert_focal_item_name_to_index(
				command_name, param_name, param_value, getter_info
			)

		# Convert option to value if needed
		if getter_info.get("getter_type") == "chose_option_dialog":
			param_value = self._convert_option_to_value(
				param_value, param_name, interactive_getters
			)

		return param_value

	# ------------

	def _convert_focal_item_name_to_index(
		self,
		command_name: str,
		param_name: str,
		param_value: object,
		getter_info: dict
	) -> int:
		"""Convert focal item name to index for script parameters.

		Args:
			command_name: Name of the command being executed
			param_name: Name of the parameter
			param_value: The value from script (item name)
			getter_info: Getter metadata dictionary

		Returns:
			Index of the item in the items list

		Raises:
			SpacesError: If param_value not found in items list
		"""
		# Use _get_items_from_source to correctly resolve dotted paths
		items = self._get_items_from_source(getter_info)

		# Convert name to index
		if param_value in items:
			return items.index(param_value)
		# else:
		title = f"{command_name} script parameter error"
		message = (
			f"Invalid value for {param_name}: '{param_value}'\n"
			f"Must be one of: {', '.join(items)}"
		)
		raise SpacesError(title, message)

	# ------------

	def _get_interactive_parameters(
		self,
		command_name: str,
		cmd_info: Mapping[str, Any],
		expected_params: list[str],
		kwargs: dict[str, Any]
	) -> dict[str, object]:
		"""Get parameters interactively from dialogs.

		Args:
			command_name: Name of the command being executed
			cmd_info: Command metadata from command_dict
			expected_params: List of expected parameter names
			kwargs: Keyword arguments passed to get_command_parameters

		Returns:
			Dictionary of parameter_name -> value

		Raises:
			SpacesError: If parameter cannot be obtained
		"""
		params = {}
		interactive_getters = cmd_info.get("interactive_getters", {})
		execute_parameters = cmd_info.get("execute_parameters", [])

		for param_name in expected_params:
			# Try various sources for the parameter value
			param_value = self._try_get_cached_or_kwarg_parameter(
				param_name, kwargs, execute_parameters
			)

			if param_value is not None:
				params[param_name] = param_value
				continue

			# Need to get from interactive dialog
			getter_info, _ = self._find_getter_info(
				command_name, param_name, interactive_getters
			)

			# Get parameter via dialog
			dialog_params = self._get_parameter_via_dialog(
				command_name, param_name, getter_info
			)
			params.update(dialog_params)

		return params

	# ------------

	def _try_get_cached_or_kwarg_parameter(
		self,
		param_name: str,
		kwargs: dict[str, Any],
		execute_parameters: list[str]
	) -> object:
		"""Try to get parameter from cache, kwargs, or execute parameters.

		Args:
			param_name: Name of the parameter to get
			kwargs: Keyword arguments passed to get_command_parameters
			execute_parameters: List of parameter names from execute method

		Returns:
			Parameter value if found, None otherwise
		"""
		obtained = self._director.obtained_parameters

		# Check if parameter was already obtained in previous call
		if param_name in obtained:
			return obtained[param_name]

		# Check if this parameter was passed as kwarg
		if param_name in kwargs:
			param_value = kwargs[param_name]
			# Store for potential future calls
			obtained[param_name] = param_value
			return param_value

		# Check if this parameter comes from execute method
		if param_name in execute_parameters:
			param_value = getattr(
				self._director.current_command, param_name, None
			)
			if param_value is not None:
				return param_value

		return None

	# ------------

	def _find_getter_info(
		self,
		command_name: str,
		param_name: str,
		interactive_getters: dict
	) -> tuple[dict, str]:
		"""Find getter info for a parameter.

		Args:
			command_name: Name of the command being executed
			param_name: Name of the parameter to find getter for
			interactive_getters: Dictionary of getter metadata

		Returns:
			Tuple of (getter_info dict, getter_param_name)

		Raises:
			SpacesError: If no getter found for parameter
		"""
		# Check if param_name is directly in interactive_getters
		if param_name in interactive_getters:
			return interactive_getters[param_name], param_name

		# Check if any getter provides this param via boolean_params
		for getter_name, getter_data in interactive_getters.items():
			boolean_params = getter_data.get("boolean_params", [])
			if param_name in boolean_params:
				return getter_data, getter_name

		# No interactive getter defined for this parameter
		title = f"{command_name} metadata error"
		message = (
			f"No interactive getter defined for "
			f"parameter: {param_name}\n"
			f"Add '{param_name}' to interactive_getters "
			f"or boolean_params in command_dict"
		)
		raise SpacesError(title, message)

	# ------------

	def _get_parameter_via_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict[str, Any]
	) -> dict[str, object]:
		"""Get parameter value via interactive dialog.

		Args:
			command_name: Name of the command being executed
			param_name: Name of the parameter to get
			getter_info: Getter metadata dictionary

		Returns:
			Dictionary with parameter(s) obtained from dialog

		Raises:
			SpacesError: If dialog cancelled or unknown getter type
		"""
		getter_type = getter_info.get("getter_type")

		# Map getter types to handler methods
		dialog_handlers = {
			"file_dialog": self._handle_file_dialog,
			"set_value_dialog": self._handle_set_value_dialog,
			"pair_of_points_dialog": self._handle_pair_of_points_dialog,
			"chose_option_dialog": self._handle_chose_option_dialog,
			"plane_dialog": self._handle_plane_dialog,
			"focal_item_dialog": self._handle_focal_item_dialog,
			"get_integer_dialog": self._handle_get_integer_dialog,
			"get_string_dialog": self._handle_get_string_dialog,
			# "get_coordinates_dialog": self._handle_get_coordinates_dialog,
			"modify_items_dialog": self._handle_modify_items_dialog,
			"select_items_dialog": self._handle_select_items_dialog,
			"modify_values_dialog": self._handle_modify_values_dialog,
			"move_dialog": self._handle_move_dialog,
			"matrix_dialog": self._handle_matrix_dialog,
			"set_names_dialog": self._handle_set_names_dialog,
		}

		handler = dialog_handlers.get(getter_type)
		if handler is None:
			title = f"{command_name} metadata error"
			message = (
				f"Unknown getter_type '{getter_type}' for "
				f"parameter: {param_name}"
			)
			raise SpacesError(title, message)

		return handler(command_name, param_name, getter_info)

	# ------------

	def _handle_file_dialog(
		self,
		command_name: str,  # noqa: ARG002
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle file dialog parameter getter."""
		caption = getter_info.get("caption", "Open file")
		file_filter = getter_info.get("filter", "*.*")
		mode = getter_info.get("mode", "open")
		directory = getter_info.get("directory")

		# Use appropriate dialog based on mode
		if mode == "save":
			# For save operations, use getSaveFileName dialog
			dir_to_use = directory if directory is not None else "scripts"
			file_name = self._director.get_file_name_to_store_file(
				caption, file_filter, dir_to_use
			)
		else:
			# For open operations, use getOpenFileName dialog
			file_name = (
				self._director.get_file_name_and_handle_nonexistent_file_names(
					caption, file_filter, directory
				)
			)

		# Store and return
		self._director.obtained_parameters[param_name] = file_name
		return {param_name: file_name}

	# ------------

	def _handle_set_value_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle SetValueDialog parameter getter."""
		from dialogs import SetValueDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Enter value")
		label = getter_info.get("label", "")
		min_val = getter_info.get("min_val", 0)
		max_val = getter_info.get("max_val", 100)
		default = getter_info.get("default", 0)
		is_integer = getter_info.get("is_integer", False)

		# Resolve dynamic max_val if None
		if max_val is None:
			max_val = self._director.evaluations_active.nitem

		dialog = SetValueDialog(
			title, label, min_val, max_val, is_integer, default
		)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		value = dialog.getValue()
		param_value = int(value) if is_integer else value

		# Store and return
		self._director.obtained_parameters[param_name] = param_value
		return {param_name: param_value}

	# ------------

	def _handle_pair_of_points_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle PairofPointsDialog parameter getter."""
		from dialogs import PairofPointsDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Select two points")
		items = self._get_items_from_source(getter_info)

		dialog = PairofPointsDialog(title, items)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		selected = dialog.selected_items()

		# Store and return
		self._director.obtained_parameters[param_name] = selected
		return {param_name: selected}

	# ------------

	def _handle_chose_option_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle ChoseOptionDialog parameter getter."""
		from dialogs import ChoseOptionDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Choose option")
		options_title = getter_info.get("options_title", "Select one:")
		options = getter_info.get("options", [])

		# Support dynamic options building
		options_builder = getter_info.get("options_builder")
		if options_builder:
			options = self._build_dynamic_options(
				options_builder, getter_info
			)

		dialog = ChoseOptionDialog(
			title,
			options_title,
			options,
			# -1 opens the dialog with nothing selected
			default_index=getter_info.get("default_index", -1),
		)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		# Get the value to return - use values mapping if provided
		values = getter_info.get("values")
		if values:
			selected_value = values[dialog.selected_option]
		else:
			selected_value = options[dialog.selected_option]

		# Store and return
		self._director.obtained_parameters[param_name] = selected_value
		return {param_name: selected_value}

	# ------------

	def _handle_plane_dialog(
		self,
		command_name: str,
		param_name: str,  # noqa: ARG002
		getter_info: dict
	) -> dict[str, object]:
		"""Handle plane dialog parameter getter for Settings - plane."""
		from dialogs import ChoseOptionDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Settings - plane")
		dim_names = self._director.configuration_active.dim_names
		ndim = len(dim_names)

		# Get current axis names to use as defaults
		current_hor = self._director.configuration_active.hor_axis_name
		current_vert = self._director.configuration_active.vert_axis_name
		hor_default_index = dim_names.index(current_hor)

		# Ask for horizontal axis dimension
		hor_dialog = ChoseOptionDialog(
			title,
			"Select dimension for horizontal axis:",
			dim_names,
			default_index=hor_default_index
		)
		result = hor_dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		hor_axis_name = dim_names[hor_dialog.selected_option]

		if ndim == MAXIMUM_NUMBER_OF_DIMENSIONS_FOR_PLOTTING:
			# For 2D, vertical is automatic (the other dimension)
			vert_axis_name = (
				dim_names[1] if hor_dialog.selected_option == 0
				else dim_names[0]
			)
		else:
			# For 3D+, ask which dimension for vertical axis
			vert_options = [d for d in dim_names if d != hor_axis_name]
			vert_default_index = vert_options.index(current_vert)

			vert_dialog = ChoseOptionDialog(
				title,
				"Select dimension for vertical axis:",
				vert_options,
				default_index=vert_default_index
			)
			result = vert_dialog.exec()
			if result != QDialog.DialogCode.Accepted:
				self._raise_cancelled_error(command_name)

			vert_axis_name = vert_options[vert_dialog.selected_option]

		# Store and return both parameters
		obtained = self._director.obtained_parameters
		obtained["horizontal"] = hor_axis_name
		obtained["vertical"] = vert_axis_name
		return {"horizontal": hor_axis_name, "vertical": vert_axis_name}

	# ------------

	def _handle_focal_item_dialog(
		self,
		command_name: str,  # noqa: ARG002
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle focal item dialog parameter getter."""
		title = getter_info.get("title", "Select item")
		label = getter_info.get("label", "Select an item:")
		items = self._get_items_from_source(getter_info)

		# Call get_focal_item_from_user which returns index
		focus_index = self.get_focal_item_from_user(title, label, items)

		# Store and return
		self._director.obtained_parameters[param_name] = focus_index
		return {param_name: focus_index}

	# ------------

	def _handle_get_integer_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle GetIntegerDialog parameter getter."""
		from dialogs import GetIntegerDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Enter value")
		message = getter_info.get("message", "")
		min_value = getter_info.get("min_value", 1)
		max_value = getter_info.get("max_value", 100)
		default_value = getter_info.get("default_value")

		dialog = GetIntegerDialog(
			title, message, min_value, max_value, default_value
		)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		value = dialog.get_value()

		# Store and return
		self._director.obtained_parameters[param_name] = value
		return {param_name: value}

	# ------------

	def _handle_get_string_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle GetStringDialog parameter getter."""
		from dialogs import GetStringDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Enter text")
		message = getter_info.get("message", "")
		max_length = getter_info.get("max_length", 32)
		default_value = getter_info.get("default_value", "")

		dialog = GetStringDialog(
			title, message, max_length, default_value
		)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		value = dialog.get_value()

		# Store and return
		self._director.obtained_parameters[param_name] = value
		return {param_name: value}

	# ------------

	# def _handle_get_coordinates_dialog(
	# 	self,
	# 	command_name: str,
	# 	param_name: str,
	# 	getter_info: dict
	# ) -> dict[str, object]:
	# 	"""Handle GetCoordinatesDialog parameter getter."""
	# 	from dialogs import GetCoordinatesDialog
	# 	from PySide6.QtWidgets import QDialog
	#
	# 	title = getter_info.get("title", "Enter coordinates")
	# 	message = getter_info.get("message", "")
	# 	ndim = getter_info.get("ndim", 2)
	#
	# 	dialog = GetCoordinatesDialog(title, message, ndim)
	# 	result = dialog.exec()
	# 	if result != QDialog.DialogCode.Accepted:
	# 		self._raise_cancelled_error(command_name)
	#
	# 	coordinates = dialog.get_coordinates()
	#
	# 	# Store and return
	# 	self._director.obtained_parameters[param_name] = coordinates
	# 	return {param_name: coordinates}

	# ------------

	def _handle_modify_items_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle ModifyItemsDialog parameter getter."""
		from dialogs import ModifyItemsDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Select items")
		items = self._get_items_from_source(getter_info)
		default_values = self._get_default_values(getter_info)

		dialog = ModifyItemsDialog(title, items, default_values)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		selected_list = dialog.selected_items()

		# Special handling: convert list to individual boolean parameters
		if getter_info.get("converts_to_booleans", False):
			return self._convert_to_boolean_params(
				getter_info, items, selected_list
			)
		# else:
		# Normal behavior: return the list
		self._director.obtained_parameters[param_name] = selected_list
		return {param_name: selected_list}

	# ------------

	def _handle_select_items_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle SelectItemsDialog parameter getter."""
		from dialogs import SelectItemsDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Select items")
		items = self._get_items_from_source(getter_info)

		dialog = SelectItemsDialog(title, items)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		selected_items = dialog.selected_items()

		# Store and return
		self._director.obtained_parameters[param_name] = selected_items
		return {param_name: selected_items}

	# ------------

	def _handle_modify_values_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle ModifyValuesDialog parameter getter."""
		from dialogs import ModifyValuesDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Modify values")
		labels = getter_info.get("labels", [])
		defaults = self._get_numeric_defaults(getter_info)
		is_integer = getter_info.get("is_integer", False)

		dialog = ModifyValuesDialog(title, labels, is_integer, defaults)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		values = dialog.selected_items()

		# If boolean_params defined, unpack values to individual params
		boolean_params = getter_info.get("boolean_params", [])
		if boolean_params:
			params = {}
			obtained = self._director.obtained_parameters
			for each_param, (_, value) in zip(
				boolean_params, values, strict=True
			):
				params[each_param] = value
				obtained[each_param] = value
			return params
		# else:
		self._director.obtained_parameters[param_name] = values
		return {param_name: values}

	# ------------

	def _handle_move_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle MoveDialog parameter getter."""
		from dialogs import MoveDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Move points")
		value_title = getter_info.get("value_title", "Distance:")
		n_dimensions = getter_info.get("n_dimensions", 2)
		options = getter_info.get(
			"options",
			[f"Dimension {i+1}" for i in range(n_dimensions)]
		)

		dialog = MoveDialog(title, value_title, options)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		selected_dim = dialog.getSelectedOption()
		distance = dialog.getDecimalValue()
		dims_and_dists = (selected_dim, distance)

		# Store and return
		self._director.obtained_parameters[param_name] = dims_and_dists
		return {param_name: dims_and_dists}

	# ------------

	def _handle_matrix_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle MatrixDialog parameter getter."""
		from dialogs import MatrixDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Enter matrix")
		label = getter_info.get("label", "")
		column_labels = getter_info.get("column_labels", [])
		row_labels = getter_info.get("row_labels", [])

		dialog = MatrixDialog(title, label, column_labels, row_labels)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		matrix = dialog.get_matrix()

		# Store and return
		self._director.obtained_parameters[param_name] = matrix
		return {param_name: matrix}

	# ------------

	def _handle_set_names_dialog(
		self,
		command_name: str,
		param_name: str,
		getter_info: dict
	) -> dict[str, object]:
		"""Handle SetNamesDialog parameter getter."""
		from dialogs import SetNamesDialog  # noqa: PLC0415
		from PySide6.QtWidgets import QDialog  # noqa: PLC0415

		title = getter_info.get("title", "Set names")
		label = getter_info.get("label", "Enter names:")
		names = getter_info.get("names", [])
		max_chars = getter_info.get("max_chars", 50)

		dialog = SetNamesDialog(title, label, names, max_chars)
		result = dialog.exec()
		if result != QDialog.DialogCode.Accepted:
			self._raise_cancelled_error(command_name)

		new_names = dialog.getNames()

		# Store and return
		self._director.obtained_parameters[param_name] = new_names
		return {param_name: new_names}

	# ------------

	def _get_items_from_source(self, getter_info: dict[str, Any]) -> list:
		"""Get items list from items_source attribute or items key.

		Args:
			getter_info: Getter metadata dictionary

		Returns:
			List of items
		"""
		items_source = getter_info.get("items_source")
		if items_source:
			# Handle dotted attribute paths
			obj = self._director
			for attr_name in items_source.split("."):
				obj = getattr(obj, attr_name)
			return cast("list", obj)
		# else:
		return getter_info.get("items", [])

	# ------------

	def _get_default_values(
		self, getter_info: dict[str, Any]
	) -> list | None:
		"""Get default values for dialog.

		Args:
			getter_info: Getter metadata dictionary

		Returns:
			List of default values or None
		"""
		default_values = getter_info.get("default_values")

		# Resolve dynamic defaults if defaults_source is specified
		defaults_source = getter_info.get("defaults_source")
		if defaults_source:
			# Get current values from common instance
			default_values = [
				getattr(self, attr_name)
				for attr_name in defaults_source
			]

		return default_values

	# ------------

	def _get_numeric_defaults(self, getter_info: dict[str, Any]) -> list:
		"""Get numeric default values for ModifyValuesDialog.

		Args:
			getter_info: Getter metadata dictionary

		Returns:
			List of default numeric values
		"""
		defaults = getter_info.get("defaults", [])

		# Resolve dynamic defaults if defaults_source is specified
		defaults_source = getter_info.get("defaults_source")
		if defaults_source:
			# Get current values from common instance
			multiplier = getter_info.get("defaults_multiplier", 1)
			# Support per-field multipliers
			if isinstance(multiplier, list):
				defaults = [
					getattr(self, attr_name) * mult
					for attr_name, mult in zip(
						defaults_source, multiplier, strict=True
					)
				]
			else:
				defaults = [
					getattr(self, attr_name) * multiplier
					for attr_name in defaults_source
				]

		return defaults

	# ------------

	def _build_dynamic_options(
		self,
		options_builder: str,
		getter_info: dict
	) -> list:
		"""Build dynamic options list using builder method.

		Args:
			options_builder: Name of builder method
			getter_info: Getter metadata dictionary

		Returns:
			List of options
		"""
		builder_method = getattr(self, options_builder, None)
		if builder_method:
			options_source = getter_info.get("options_source")
			if options_source:
				# Get source data (e.g., dim_names from configuration)
				obj = self._director
				for attr_name in options_source.split("."):
					obj = getattr(obj, attr_name)
				return builder_method(obj)

		return getter_info.get("options", [])

	# ------------

	def _convert_to_boolean_params(
		self,
		getter_info: dict[str, Any],
		items: list,
		selected_list: list
	) -> dict[str, object]:
		"""Convert selected items list to individual boolean parameters.

		Args:
			getter_info: Getter metadata dictionary
			items: Full list of items
			selected_list: List of selected items

		Returns:
			Dictionary of boolean parameter names to values
		"""
		params = {}
		obtained = self._director.obtained_parameters
		boolean_params = getter_info.get("boolean_params", [])

		# Each checkbox becomes a boolean parameter
		for idx, bool_param_name in enumerate(boolean_params):
			# Check if this item was in the selected list
			is_selected = items[idx] in selected_list
			params[bool_param_name] = is_selected
			obtained[bool_param_name] = is_selected

		return params

	# ------------

	def _raise_cancelled_error(self, command_name: str) -> None:
		"""Raise a standardized error for cancelled dialogs.

		Args:
			command_name: Name of the command being executed

		Raises:
			SpacesError: Always raises with cancellation message
		"""
		title = f"{command_name} cancelled"
		message = "Operation cancelled by user"
		raise SpacesError(title, message)

	# ------------------------------------------------------------------------

	def format_parameters_for_display(
		self, command_name: str, params: dict
	) -> dict:
		"""Convert parameter values from internal format to display format.

		This method is used when displaying or saving command parameters
		in scripts. It converts internal representations (like indices)
		to user-friendly representations (like names).

		For focal_item_dialog parameters, convert indices to names.
		Other parameter types are returned unchanged.

		Args:
			command_name: Name of the command (e.g., "Paired")
			params: Dictionary of parameter_name -> value

		Returns:
			Dictionary of parameter_name -> formatted_value
		"""
		from dictionaries import command_dict  # noqa: PLC0415

		# Get metadata for this command
		cmd_info = command_dict.get(command_name, {})
		interactive_getters = cmd_info.get("interactive_getters", {})

		# Format each parameter
		formatted_params = {}
		for param_name, param_value in params.items():
			getter_info = interactive_getters.get(param_name, {})
			getter_type = getter_info.get("getter_type")

			# Convert index to name for focal_item_dialog parameters
			if getter_type == "focal_item_dialog":
				items_source = getter_info.get("items_source")
				if items_source:
					# Handle dotted attribute paths
					# like "configuration_active.point_names"
					obj = self._director
					for attr in items_source.split("."):
						obj = getattr(obj, attr)
					items = cast("list", obj)
				else:
					items = getter_info.get("items", [])

				# If param_value is an integer index, convert to name
				is_valid_index = (
					isinstance(param_value, int) and
					0 <= param_value < len(items)
				)
				if is_valid_index:
					formatted_params[param_name] = items[param_value]
				else:
					formatted_params[param_name] = param_value
			else:
				# Keep other parameter types unchanged
				formatted_params[param_name] = param_value

		return formatted_params

	# ------------------------------------------------------------------------

	def parse_command_name_from_line(self, parts: list[str]) -> str:
		"""Parse command name from line parts by matching against command_dict.

		Finds the longest command name from command_dict that matches
		the beginning of the line. This works for any command length
		without arbitrary word limits.

		Args:
			parts: List of whitespace-separated tokens from script line

		Returns:
			The command name (may be multi-word like "Factor analysis
			machine learning")
		"""
		from dictionaries import command_dict  # noqa: PLC0415

		line_text = " ".join(parts)

		# Find all commands that match the beginning of the line
		matching_commands = [
			cmd for cmd in command_dict
			if line_text.startswith(cmd + " ") or line_text == cmd
		]

		# Return the longest match (most specific)
		if matching_commands:
			return max(matching_commands, key=len)

		# No match found
		return parts[0] if parts else ""

	# ------------------------------------------------------------------------

	def parse_script_line(self, line: str) -> tuple[str, dict]:
		"""Parse a script line into command name and parameters.

		Args:
			line: Script line (e.g.,
				"Reference points contest=['Carter', 'Ford']")

		Returns:
			Tuple of (command_name, params_dict)
		"""
		# Split into tokens, but preserve quoted strings and brackets
		# For now, use simple split - parameters will be parsed separately
		parts = line.split()

		# Find command name (may be multi-word)
		command_name = self.parse_command_name_from_line(parts)

		# Parse parameters from remainder of line
		param_start = len(command_name.split())
		param_str = " ".join(parts[param_start:])
		params_dict = self._parse_parameter_string(param_str)

		return command_name, params_dict

	# ------------------------------------------------------------------------

	def _parse_parameter_string(self, param_str: str) -> dict[str, object]:
		"""Parse parameter string into key=value dictionary.

		Args:
			param_str: String containing key=value pairs
				(e.g., "file='path.txt' contest=['A', 'B']")

		Returns:
			Dictionary of parameter_name -> value
		"""
		params_dict = {}
		if not param_str:
			return params_dict

		# Initialize parsing state
		state = {
			"current_key": None,
			"current_value": "",
			"in_brackets": 0,
			"in_quotes": False,
			"quote_char": None
		}

		# Parse character by character
		for char in param_str:
			self._process_parameter_character(
				char, state, params_dict
			)

		# Handle last parameter
		self._finalize_parameter(state, params_dict)

		return params_dict

	# ------------

	def _process_parameter_character(
		self,
		char: str,
		state: dict[str, Any],
		params_dict: dict[str, object]
	) -> None:
		"""Process a single character during parameter string parsing.

		Args:
			char: The character to process
			state: Current parsing state dictionary
			params_dict: Dictionary being built with parameters

		Modifies:
			state and params_dict are updated in place
		"""
		if char in '"\'':
			self._handle_quote_character(char, state)
		elif self._is_key_value_separator(char, state):
			state["current_key"] = state["current_value"].strip().lower()
			state["current_value"] = ""
		elif char in "[{(":
			state["in_brackets"] += 1
			state["current_value"] += char
		elif char in "]})":
			state["in_brackets"] -= 1
			state["current_value"] += char
		elif self._is_parameter_separator(char, state):
			self._finalize_parameter(state, params_dict)
		else:
			state["current_value"] += char

	# ------------

	def _handle_quote_character(
		self, char: str, state: dict[str, Any]
	) -> None:
		"""Handle quote character in parameter parsing.

		Args:
			char: The quote character
			state: Current parsing state dictionary

		Modifies:
			state is updated in place
		"""
		if not state["in_quotes"]:
			state["in_quotes"] = True
			state["quote_char"] = char
		elif char == state["quote_char"]:
			state["in_quotes"] = False
			state["quote_char"] = None
		state["current_value"] += char

	# ------------

	def _is_key_value_separator(
		self, char: str, state: dict[str, Any]
	) -> bool:
		"""Check if character is a key=value separator.

		Args:
			char: The character to check
			state: Current parsing state dictionary

		Returns:
			True if this is a key=value separator
		"""
		return (char == "=" and state["current_key"] is None and
				state["in_brackets"] == 0 and not state["in_quotes"])

	# ------------

	def _is_parameter_separator(
		self, char: str, state: dict[str, Any]
	) -> bool:
		"""Check if character is a parameter separator (space).

		Args:
			char: The character to check
			state: Current parsing state dictionary

		Returns:
			True if this is a parameter separator
		"""
		return (char == " " and state["in_brackets"] == 0 and
				not state["in_quotes"])

	# ------------

	def _finalize_parameter(
		self, state: dict[str, Any], params_dict: dict[str, object]
	) -> None:
		"""Finalize and store a complete parameter.

		Args:
			state: Current parsing state dictionary
			params_dict: Dictionary being built with parameters

		Modifies:
			state and params_dict are updated in place
		"""
		if state["current_key"] and state["current_value"]:
			params_dict[state["current_key"]] = self._parse_parameter_value(
				state["current_value"].strip()
			)
			state["current_key"] = None
			state["current_value"] = ""

	# ------------------------------------------------------------------------

	def _parse_parameter_value(self, value_str: str) -> object:
		"""Parse a parameter value string into appropriate Python type.

		Args:
			value_str: String representation of value
				(e.g., "'text'", "[1, 2]", "42")

		Returns:
			Parsed value as appropriate Python type
		"""
		import ast  # noqa: PLC0415

		# Try to evaluate Python literals (lists, dicts, numbers, etc.)
		try:
			return ast.literal_eval(value_str)
		except (ValueError, SyntaxError):
			# Not a Python literal, store as string
			# Remove quotes if present
			if (
				(value_str.startswith('"') and value_str.endswith('"'))
				or (value_str.startswith("'") and value_str.endswith("'"))
			):
				return value_str[1:-1]
			return value_str

	# ------------------------------------------------------------------------

	def capture_and_push_undo_state(
		self,
		command_name: str,
		command_type: str,
		parameters: dict
	) -> None:
		"""Capture state and push onto the undo stack.

		This is a helper function that consolidates the repetitive pattern
		of creating a CommandState, capturing various feature states based
		on the command's state_capture configuration, and pushing it onto
		the undo stack.

		Args:
			command_name: Name of the command (e.g., "Rotate", "Rescale")
			command_type: Type of command ("active", "passive", or "script")
			parameters: Dict of command-specific parameters to store

		Raises:
			SpacesError: If a feature in state_capture is not supported
		"""
		from command_state import CommandState  # noqa: PLC0415
		from dictionaries import command_dict  # noqa: PLC0415
		from datetime import datetime  # noqa: PLC0415

		cmd_state = CommandState(command_name, command_type, parameters)
		cmd_state.timestamp = \
			datetime.now().strftime("%Y-%m-%d %H:%M:%S") # noqa: DTZ005

		# Capture all required feature states
		state_capture_list = command_dict[command_name]["state_capture"]
		self._capture_feature_states(
			cmd_state, state_capture_list, command_name)

		# Clear redo stack when a new command executes (not undo/redo)
		# Passive commands don't clear redo stack - they're read-only
		# and shouldn't affect undo/redo navigation
		if command_name not in ["Undo", "Redo"] and command_type != "passive":
			self._director.clear_redo_stack()

		self._director.push_undo_state(cmd_state)
		if cmd_state.command_params:
			param_str = ", ".join(
				f"{k}={v}" for k, v in cmd_state.command_params.items()
			)
			print(f"\nInput: {param_str}\n")
		return

	# ------------------------------------------------------------------------

	def _capture_feature_states(
		self,
		cmd_state: CommandState,
		state_capture_list: list[str],
		command_name: str
	) -> None:
		"""Capture all required feature states for a command.

		Args:
			cmd_state: CommandState object to capture states into
			state_capture_list: List of feature names to capture
			command_name: Name of the command (for error messages)

		Raises:
			SpacesError: If a feature in state_capture is not supported
		"""
		# Map feature names to their capture methods
		capture_methods = {
			"configuration": cmd_state.capture_configuration_state,
			"target": cmd_state.capture_target_state,
			"scores": cmd_state.capture_scores_state,
			"similarities": cmd_state.capture_similarities_state,
			"uncertainty": cmd_state.capture_uncertainty_state,
			"rivalry": cmd_state.capture_rivalry_state,
			"correlations": cmd_state.capture_correlations_state,
			"evaluations": cmd_state.capture_evaluations_state,
			"individuals": cmd_state.capture_individuals_state,
			"grouped_data": cmd_state.capture_grouped_data_state,
			"settings": cmd_state.capture_settings_state,
		}

		for feature_name in state_capture_list:
			capture_method = capture_methods.get(feature_name)
			if capture_method is None:
				title = f"Unsupported item in state_capture for {command_name}"
				message = (
					f"Item '{feature_name}' is not supported by "
					"capture_and_push_undo_state().\n"
					"Supported items:"
					f" {', '.join(sorted(capture_methods.keys()))}"
				)
				raise SpacesError(title, message)

			capture_method(self._director)

	# ------------------------------------------------------------------------

	def push_passive_command_to_undo_stack(
		self,
		command_name: str,
		parameters: dict | None = None
	) -> None:
		"""Push a passive command onto the undo stack for script generation.

		Passive commands don't modify application state, so they don't need
		state snapshots. However, they must be recorded in the undo stack
		so they appear in saved scripts.

		Note: This should NOT be used for script-type commands (OpenScript,
		SaveScript, ViewScript), which should be excluded from script
		generation.

		Args:
			command_name: Name of the passive command
			parameters: Dict of command-specific parameters to store (optional)
		"""
		from command_state import CommandState  # noqa: PLC0415
		from datetime import datetime  # noqa: PLC0415

		cmd_state = CommandState(command_name, "passive", parameters or {})
		cmd_state.timestamp = \
			datetime.now().strftime("%Y-%m-%d %H:%M:%S") # noqa: DTZ005

		# Passive commands don't clear redo stack - they're read-only
		# and shouldn't affect undo/redo navigation

		self._director.push_undo_state(cmd_state)
		return

	# ------------------------------------------------------------------------

	def event_driven_automatic_restoration(self) -> None:
		"""Automatically restore previous state from undo stack.

		Used after critical errors where restoration is always appropriate.
		Pops undo state and restores it without user interaction.
		Caller should raise exception after this returns.
		"""
		cmd_state = self._director.pop_undo_state()
		if cmd_state is not None:
			cmd_state.restore_all_state(self._director)
		return

	# ------------------------------------------------------------------------

	def _was_feature_empty_in_state(
		self,
		cmd_state: CommandState,
		feature_name: str
	) -> bool:
		"""Check if feature was empty in the captured state.

		Args:
			cmd_state: The CommandState to check
			feature_name: Name of feature to check

		Returns:
			True if feature was empty, False otherwise
		"""
		if cmd_state.state_snapshot is None:
			return True

		if feature_name not in cmd_state.state_snapshot:
			return True

		snapshot = cmd_state.state_snapshot[feature_name]

		# Map feature names to their emptiness check functions
		# Each function takes the snapshot and returns True if empty
		emptiness_checks = {
			"correlations": lambda s: s.nitem == 0 or not s.correlations,
			"evaluations": lambda s: s.evaluations.empty,
			"scores": lambda s: s.scores.empty,
			"configuration": lambda s: s.npoint == 0,
			"similarities": lambda s: s.nreferent == 0,
			"target": lambda s: s.npoint == 0,
			"grouped_data": lambda s: s.ngroups == 0,
			"individuals": lambda s: s.n_individ == 0,
		}

		check_function = emptiness_checks.get(feature_name)
		if check_function is None:
			return False

		return check_function(snapshot)

	# ------------------------------------------------------------------------

	def event_driven_optional_restoration(self, feature_name: str) -> bool:
		"""Ask user whether to restore state, clean up if declined.

		If previous state was empty, automatically clears without asking.
		Shows dialog asking user to restore previous state only when there's
		actually something to restore.
		- If user chooses Yes: Restore from undo stack
		- If user chooses No: Empty/clear the feature data

		Either way, data will be consistent (restored or empty).

		Args:
			feature_name: Name of feature (e.g., "configuration")
				Used to derive dialog title/message and for cleanup

		Returns:
			bool: True if state was RESTORED (has data from previous state),
				False if state was CLEARED (feature is now empty)
		"""
		# Peek at undo state to see if there's anything to restore
		cmd_state = self._director.peek_undo_state()

		# If no undo state exists, nothing to restore
		if cmd_state is None:
			return False

		if self._was_feature_empty_in_state(cmd_state, feature_name):
			# Previous state was empty - just clear and pop without asking
			attr_name = f"{feature_name}_active"
			current_feature = getattr(self._director, attr_name)
			feature_class = type(current_feature)
			setattr(
				self._director,
				attr_name,
				feature_class(self._director)
			)
			self._director.pop_undo_state()
			return False  # Feature was cleared, not restored
		# Build dialog content based on feature
		feature_display_names = {
			"configuration": "Configuration",
			"similarities": "Similarities",
			"correlations": "Correlations",
			"evaluations": "Evaluations",
			"grouped_data": "Grouped Data",
			"individuals": "Individuals",
			"scores": "Scores",
			"target": "Target",
		}

		display_name = feature_display_names.get(
			feature_name,
			feature_name.title()
		)

		title = f"{display_name} Validation Failed"
		message = (
			f"The {display_name.lower()} data failed validation.\n\n"
			f"Restore previous {display_name.lower()} state?\n\n"
			f"Choosing 'No' will clear the {display_name.lower()} data."
		)

		# Show Yes/No dialog - if dialog fails, restore to be safe
		try:
			reply = QMessageBox.question(
				None,
				title,
				message,
				QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
				QMessageBox.StandardButton.Yes
			)

			if reply == QMessageBox.StandardButton.Yes:
				# Restore from undo stack
				cmd_state = self._director.pop_undo_state()
				if cmd_state is not None:
					cmd_state.restore_all_state(self._director)
				return True  # Feature was restored
			else:
				# User chose No - clear the feature by reinitializing it
				# The caller is expected to have the appropriate Feature class
				# imported and will pass the feature_name that corresponds to
				# an attribute like "{feature_name}_active" on director
				attr_name = f"{feature_name}_active"

				# Get the current feature's class and reinitialize
				current_feature = getattr(self._director, attr_name)
				feature_class = type(current_feature)
				setattr(
					self._director,
					attr_name,
					feature_class(self._director)
				)

				# Pop the undo state to keep the stack consistent
				self._director.pop_undo_state()
				return False  # Feature was cleared, not restored

		except RuntimeError:
			# Dialog failed - automatically restore to be safe
			cmd_state = self._director.pop_undo_state()
			if cmd_state is not None:
				cmd_state.restore_all_state(self._director)
			return True

	# ------------------------------------------------------------------------

	def rank_when_similarities_match_configuration(self) -> None:
		"""Create ranks_df when both similarities and configuration exist.

		This function coordinates between similarities and configuration data
		to create ranked dataframes used for Shepard diagrams and other
		analyses. It should be called whenever similarities or configuration
		are loaded or when transformations change distances.
		"""
		if self.have_similarities() and self.have_active_configuration():
			self._director.similarities_active.\
				create_ranked_similarities_dataframe()

			self._director.similarities_active.\
				duplicate_ranked_similarities(self)
			self._director.similarities_active.\
				compute_differences_in_ranks()

		return

	# ------------------------------------------------------------------------

	def read_individuals_file(
		self,
		file_name: str,
		individuals_active: IndividualsFeature
	) -> None:
		"""Read individuals data from CSV file into individuals_active.

		Reads a CSV file with type validation and populates the
		individuals_active feature.

		Args:
			file_name: Path to the individuals CSV file
			individuals_active: IndividualsFeature instance to populate

		Raises:
			SpacesError: If file format is invalid or type check fails
		"""
		_individuals_error_bad_input_title = "Individuals problem"
		_individuals_error_bad_input_message = (
			"Input is inconsistent with an individuals file.\nLook at "
			"the contents of file and try again."
		)
		try:
			# Read CSV with type validation
			df = self.read_csv_with_type_check(file_name, "INDIVIDUALS")
			individuals_active.ind_vars = df
			individuals_active.n_individ = len(df)

			# Extract additional metadata from the dataframe
			if not df.empty:
				individuals_active.nitem = len(df)
				individuals_active.item_names = df.columns.tolist()
				individuals_active.item_labels = [
					name[:4] for name in individuals_active.item_names
				]
		except SpacesError as e:
			self.event_driven_automatic_restoration()
			raise SpacesError(
				_individuals_error_bad_input_title,
				_individuals_error_bad_input_message,
			) from e
		return

	# ------------------------------------------------------------------------

	def write_csv_with_type_header(
		self,
		df: pd.DataFrame,
		file_name: str,
		file_type: str,
		*,
		index: bool = True,
	) -> None:
		"""Write CSV file with type identification header.

		Writes a comment line identifying the file type as the first line,
		followed by the CSV data. This allows validation when reading.

		Args:
			df: DataFrame to write
			file_name: Path to output file
			file_type: Type identifier (e.g., 'SCORES', 'EVALUATIONS',
				'INDIVIDUALS')
			index: Whether to write the row index (as DataFrame.to_csv)

		Example:
			File will start with:
			# TYPE: SCORES
			label1,label2,label3
			1.0,2.0,3.0
		"""
		with Path(file_name).open('w', encoding='utf-8') as f:
			f.write(f"# TYPE: {file_type.upper()}\n")
		df.to_csv(file_name, mode='a', index=index)
		return

	# ------------------------------------------------------------------------

	def read_csv_with_type_check(
		self,
		file_name: str,
		expected_type: str
	) -> pd.DataFrame:
		"""Read CSV file and verify type header.

		Reads a CSV file that was written with write_csv_with_type_header(),
		verifying that the type identifier matches expectations.

		Args:
			file_name: Path to input file
			expected_type: Expected file type (e.g., 'SCORES', 'EVALUATIONS')

		Returns:
			DataFrame with data (comment lines automatically skipped)

		Raises:
			SpacesError: If file not found, permission denied, type header
				missing, or type mismatch
		"""
		try:
			# Check type header
			with Path(file_name).open('r', encoding='utf-8') as f:
				first_line = f.readline().strip()
				if not first_line.startswith("# TYPE:"):
					self.event_driven_automatic_restoration()
					file_type_title="Missing File Type"
					file_type_message=(
						"This file does not have a type identifier.\n"
						f"Expected '# TYPE: {expected_type.upper()}' "
						"as first line."
					)
					raise SpacesError(file_type_title, file_type_message)

				file_type = first_line.split(":", 1)[1].strip()
				if file_type != expected_type.upper():
					self.event_driven_automatic_restoration()
					
					wrong_type_title = "Wrong File Type"
					wrong_type_message = (
						"This file has an incorrect type identifier.\n"
						f"Expected '# TYPE: {expected_type.upper()}' "
					)
					raise SpacesError(wrong_type_title, wrong_type_message)
			# Read the data (comments are automatically skipped)
			return pd.read_csv(file_name, comment='#')

		except FileNotFoundError:
			self.event_driven_automatic_restoration()
			file_not_found_title = "File Not Found"
			file_not_found_message = f"Could not find file: {file_name}"
			raise SpacesError(file_not_found_title, file_not_found_message
				) from None
		except PermissionError:
			self.event_driven_automatic_restoration()
			
			permission_denied_title = "Permission Denied"
			permission_denied_message = f"Cannot read file: {file_name}"
			raise SpacesError(
				permission_denied_title,
				permission_denied_message
				) from None
		except pd.errors.EmptyDataError:
			self.event_driven_automatic_restoration()
			
			empty_file_title = "Empty File"
			empty_file_message = \
			"The file is empty or contains only the type header: "
			f"{file_name}"
			raise SpacesError(empty_file_title, empty_file_message) from None
		except pd.errors.ParserError as e:
			self.event_driven_automatic_restoration()
			cvs_parse_title = "CSV Parse Error"
			cvs_parse_message = f"Unable to parse CSV file: {file_name}\n{e}"
			raise SpacesError(cvs_parse_title, cvs_parse_message
			) from e

	# ------------------------------------------------------------------------

	def print_to_printer(self, text: str) -> None:
		"""Send text to a physical printer."""

		printer = QPrinter(QPrinter.PrinterMode.HighResolution)
		dialog = QPrintDialog(printer)

		if dialog.exec() == QDialog.DialogCode.Accepted:
			document = QTextDocument()
			# Use a monospaced font for alignment
			font = document.defaultFont()
			font.setFamily("Courier New")
			font.setStyleHint(QFont.StyleHint.Monospace)
			document.setDefaultFont(font)
			document.setPlainText(text)
			document.print_(printer)
		return

	# ------------------------------------------------------------------------

	def capture_and_print(
	self, func: Callable[..., Any], *args: object, **kwargs: object
) -> None:
		"""Capture stdout from a function and send it to a printer."""

		# Capture stdout
		old_stdout = sys.stdout
		captured_output = io.StringIO()
		sys.stdout = captured_output

		try:
			func(*args, **kwargs)
		finally:
			sys.stdout = old_stdout

		text = captured_output.getvalue()
		if text:
			self.print_to_printer(text)
		return
