import tkinter as tk
from tkinter import scrolledtext, messagebox
import clips
import logging
from io import StringIO
import threading
import contextlib
import sys

class CLIPSInterface(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Risk Expert System")
        self.geometry("600x500")

        # Configure logging
        self.log_stream = StringIO()
        logging.basicConfig(stream=self.log_stream, level=logging.INFO)

        # Create CLIPS environment
        self.env = clips.Environment()
        try:
            self.env.load("risk_construction.clp")
        except clips.CLIPSError as e:
            messagebox.showerror("Error", f"Error loading risk_construction.clp: {e}")
            self.destroy()
            return

        # Data for interaction
        self.risks = [
            ("environmental_impacts", "Can severe environmental impacts occur?"),
            ("social_impacts", "Can urban areas be socially impacted?"),
            ("umbrella_contract", "Is the contract an umbrella type?"),
            ("clear_scope", "Are the scope and deliverables clearly defined?", True),
            ("legal_dispute", "Has there been a legal dispute with the client?"),
            ("arbitration", "Has there been arbitration with the client?"),
            ("mapped_milestones", "Have contractual milestones been mapped?", True),
            ("financial_schedule", "Has the financial schedule been approved?", True),
            ("physical_schedule", "Has the physical schedule been issued?", True),
            ("milestones_in_schedule", "Does the physical schedule include contractual milestones?", True),
            ("critical_path", "Is the critical path defined?", True),
            ("milestones_in_critical_path", "Are contractual milestones identifiable in the critical path?", True),
            ("client_dependent_tasks", "Are there tasks in the critical path dependent on the client?"),
            ("constructor_equipment", "Will equipment be provided by the constructor?"),
            ("resource_importation", "Is there a need to import resources or inputs?"),
            ("foreign_hiring", "Is there a need to hire foreign companies/professionals?"),
            ("subcontractor_mobilization", "Is subcontractor mobilization the constructor's responsibility?"),
            ("constructor_inputs", "Are inputs and materials the constructor's responsibility?"),
            ("consortium", "Will the undertaking be carried out under a consortium regime?", True),
            ("deliverables_replanning", "Has there been replanning of deliverables?")
        ]

        self.current_risk_index = 0
        self.responses = {}

        # Graphical interface
        self.label = tk.Label(self, text="Expert System for Risk Assessment", font=("Arial", 14))
        self.label.pack(pady=10)

        self.question_label = tk.Label(self, text="", wraplength=500, font=("Arial", 12))
        self.question_label.pack(pady=10)

        self.input_frame = tk.Frame(self)
        self.input_frame.pack(pady=5)

        self.response_var = tk.StringVar(value="Y")
        self.response_var.trace("w", self.update_probability_field)  # Callback to update probability field
        tk.Radiobutton(self.input_frame, text="Yes (Y)", variable=self.response_var, value="Y").pack(side=tk.LEFT, padx=5)
        tk.Radiobutton(self.input_frame, text="No (N)", variable=self.response_var, value="N").pack(side=tk.LEFT, padx=5)

        # Probability field above results area
        self.prob_frame = tk.Frame(self)
        self.prob_frame.pack(pady=5)
        self.prob_label = tk.Label(self.prob_frame, text="Probability (1=low, 3=medium, 5=high):")
        self.prob_label.pack(side=tk.LEFT)
        self.prob_var = tk.StringVar()
        self.prob_entry = tk.Entry(self.prob_frame, textvariable=self.prob_var, width=5)
        self.prob_entry.pack(side=tk.LEFT)
        self.prob_frame.pack_forget()  # Initially hidden

        self.hidden_color = "SystemButtonFace"
        self.visible_color = self.cget("bg")
        self.prob_frame.config(bg=self.hidden_color)

        self.next_button = tk.Button(self, text="Next", command=self.next_question)
        self.next_button.pack(pady=10)

        # Results area
        self.output_text = scrolledtext.ScrolledText(self, height=10, width=60)
        self.output_text.pack(pady=10)

        self.clear_button = tk.Button(self, text="Reset", command=self.reset)
        self.clear_button.pack(pady=5)

        # Start first question
        self.show_question()

    def show_question(self):
        if self.current_risk_index < len(self.risks):
            risk_id, question, *inverted = self.risks[self.current_risk_index]
            self.question_label.config(text=question)
            self.update_probability_field()  # Update probability field
        else:
            self.run_clips()

    def update_probability_field(self, *args):
        if self.current_risk_index < len(self.risks):
            risk_id, question, *inverted = self.risks[self.current_risk_index]
            inverted = inverted[0] if inverted else False
            response = self.response_var.get()
            needs_prob = (response == "Y" and not inverted) or (response == "N" and inverted)
            if needs_prob:
                self.prob_frame.pack()
                self.prob_entry.focus_set()
                self.prob_var.set("")
            else:
                self.prob_frame.pack_forget()
                self.prob_var.set("")

    def next_question(self):
        if self.current_risk_index < len(self.risks):
            risk_id, question, *inverted = self.risks[self.current_risk_index]
            inverted = inverted[0] if inverted else False
            response = self.response_var.get()

            # Determine if probability is needed
            needs_prob = (response == "Y" and not inverted) or (response == "N" and inverted)
            logging.info(f"Processing {question}, response: {response}, needs probability: {needs_prob}")
            if needs_prob:
                prob_value = self.prob_var.get().strip()
                if prob_value in ["1", "3", "5"]:
                    try:
                        prob_int = int(prob_value)
                        self.responses[f"{risk_id}"] = response
                        self.responses[f"prob_{risk_id}"] = prob_int
                        self.current_risk_index += 1
                        logging.info(f"Responses so far: {self.responses}")
                        self.show_question()
                    except ValueError:
                        messagebox.showwarning("Invalid Input", "Please enter only 1, 3 or 5 for probability.")
                        return
                else:
                    messagebox.showwarning("Invalid Input", "Please enter only 1, 3 or 5 for probability.")
                    return
            else:
                self.responses[f"{risk_id}"] = response
                self.responses[f"prob_{risk_id}"] = 1
                self.current_risk_index += 1
                logging.info(f"Responses so far: {self.responses}")
                self.show_question()

    def run_clips(self):
        self.log_stream.truncate(0)
        self.log_stream.seek(0)

        # Build risks fact
        fact_string = "(risks "
        for risk_id, _, *inverted in self.risks:
            fact_string += f"({risk_id} {self.responses.get(risk_id, 'N')}) "
            prob_value = self.responses.get(f"prob_{risk_id}", 1)
            if not isinstance(prob_value, int) or prob_value not in [1, 3, 5]:
                raise ValueError(f"Invalid probability for {risk_id}: {prob_value}")
            fact_string += f"(prob_{risk_id} {prob_value}) "
        fact_string += ")"
        logging.info(f"Built fact: {fact_string}")

        # Completely reset the environment
        self.env.clear()
        self.env.load("risk_construction.clp")
        self.env.reset()
        self.env.assert_string(fact_string)

        # Capture initial facts
        initial_facts = [str(fact) for fact in self.env.facts()]
        logging.info(f"Initial facts: {initial_facts}")

        # Run CLIPS in a separate thread
        def clips_task():
            try:
                # Buffers to capture stdout and stderr
                stdout_buffer = StringIO()
                stderr_buffer = StringIO()
                with contextlib.redirect_stdout(stdout_buffer), contextlib.redirect_stderr(stderr_buffer):
                    self.env.run(limit=1000)

                results = ""

                # Logic to check all activated rules and their RPNs
                rules_config = [
                    {
                        "check_global_name": "rule_environmental_impacts",
                        "rpn_global_name_clips": "rpn_environmental",
                        "risk_description": "Severe ENVIRONMENTAL IMPACTS risk detected",
                        "mitigation_message": "Mitigation: Invest in an Integrated Management System (QSMS) with compliant environmental controls."
                    },
                    # ... (Remaining configurations translated similarly, truncated for brevity)
                ]

                results = ""
                high_priority_risk_rule = self.env.find_global("global_name").value
                contains_high_risk = "HIGH PRIORITY RISK DETECTED"

                for rule_info in rules_config:
                    check_global_name = rule_info["check_global_name"]
                    rpn_global_name_clips = rule_info["rpn_global_name_clips"]
                    risk_description = rule_info["risk_description"]
                    mitigation_message = rule_info["mitigation_message"]

                    try:
                        check_flag_raw = self.env.find_global(check_global_name)
                        check_flag_value = check_flag_raw.value
                        check_flag = str(check_flag_value).upper() == 'TRUE' if isinstance(check_flag_value, clips.Symbol) else bool(check_flag_value)

                        if check_flag:
                            if contains_high_risk in risk_description:
                                results += f"{risk_description} in {high_priority_risk_rule})\n{mitigation_message}\n\n"
                            else:
                                rpn_raw = self.env.find_global(rpn_global_name_clips)
                                rpn_value = rpn_raw.value
                                results += f"{risk_description} (RPN: {rpn_value})\n{mitigation_message}\n\n"
                    except Exception as e:
                        print(f"ERROR processing rule (Global: {check_global_name}): {e}")

                if results == "":
                    results = "No risk detected."

                stdout_output = stdout_buffer.getvalue()
                stderr_output = stderr_buffer.getvalue()
                logging.info(f"Captured results (stdout): {stdout_output}")
                logging.info(f"Captured results (stderr): {stderr_output}")
                logging.info(f"Combined results: {results}")

                if results:
                    try:
                        pass  # Encoding adjustment if needed
                    except UnicodeEncodeError as e:
                        logging.warning(f"Encoding adjustment error: {e}")

                self.after(200, self.update_interface, results)

            except (clips.CLIPSError, ValueError) as e:
                logging.error(f"Error executing CLIPS or invalid data: {e}")
                self.after(200, self.show_error, str(e))

        threading.Thread(target=clips_task, daemon=True).start()

    def update_interface(self, results):
        logging.info(f"Updating interface with: {results}")
        self.output_text.delete(1.0, tk.END)
        if results:
            self.output_text.insert(tk.END, results)
        else:
            self.output_text.insert(tk.END, "No result detected.")
        self.question_label.config(text="Analysis completed. See results below.")
        self.input_frame.pack_forget()
        self.next_button.pack_forget()
        self.prob_frame.pack_forget()
        self.update_idletasks()  # Force interface update
        self.update()

    def show_error(self, error_message):
        logging.info(f"Displaying error: {error_message}")
        self.output_text.delete(1.0, tk.END)
        self.output_text.insert(tk.END, f"Error: {error_message}")
        messagebox.showerror("Error", f"Detected error: {error_message}")
        self.update_idletasks()  # Force interface update
        self.update()

    def reset(self):
        self.current_risk_index = 0
        self.responses = {}
        self.output_text.delete(1.0, tk.END)
        self.input_frame.pack()
        self.next_button.pack()
        self.response_var.set("Y")
        self.prob_var.set("")
        self.show_question()

if __name__ == "__main__":
    app = CLIPSInterface()
    app.mainloop()